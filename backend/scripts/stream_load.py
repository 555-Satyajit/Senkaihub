"""Opens many event streams at once and reports what they cost.

Needs the API running under uvicorn and the same settings as that API. From backend/:

    uvicorn config.asgi:application --port 8000 --workers 2
    python scripts/stream_load.py --url http://localhost:8000 --pid <uvicorn's pid> --streams 500

It creates users and clans named "streamload..." and deletes them at the end, so point it at a
database of its own. It refuses to run without DEBUG.

Steps: open every stream at once, leave them idle past a keep-alive, publish events, then drop all
streams and open them again at once, as after a deploy. Normal requests are sent throughout.
"""

import argparse
import asyncio
import json
import statistics
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

PREFIX = "streamload"
CLAN_SIZE = 50
OPEN_TIMEOUT = 60  # seconds
ROUNDS = 20


def summary(seconds: list[float]) -> str:
    if not seconds:
        return "none"
    ordered = sorted(seconds)
    p95 = ordered[max(0, int(len(ordered) * 0.95) - 1)]
    return (
        f"median {statistics.median(ordered) * 1000:.0f} ms, p95 {p95 * 1000:.0f} ms,"
        f" max {ordered[-1] * 1000:.0f} ms (n={len(ordered)})"
    )


# --- Test data -----------------------------------------------------------------------------------


def create_people(count: int) -> tuple[list[tuple[int, str]], list[int]]:
    """Users in clans of 50. Returns (user id, session key) pairs and the clan ids."""
    from datetime import date

    from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY
    from django.contrib.auth.hashers import make_password
    from django.contrib.sessions.backends.db import SessionStore
    from django.utils import timezone

    from apps.clans.focuses import focus_to_use
    from apps.clans.models import Clan, ClanMembership
    from apps.users.models import User

    now = timezone.now()
    users = User.objects.bulk_create(
        User(
            username=f"{PREFIX}{i}",
            email=f"{PREFIX}{i}@example.com",
            password=make_password(None),
            onboarded_at=now,
            date_of_birth=date(2000, 1, 1),
        )
        for i in range(count)
    )
    focus = focus_to_use(None)
    clans = Clan.objects.bulk_create(
        Clan(
            name=f"{PREFIX} {i}",
            slug=f"{PREFIX}-{i}",
            tag=f"ZL{i}",
            focus=focus,
            member_count=CLAN_SIZE,
        )
        for i in range((count + CLAN_SIZE - 1) // CLAN_SIZE)
    )
    ClanMembership.objects.bulk_create(
        ClanMembership(clan=clans[i // CLAN_SIZE], user=user) for i, user in enumerate(users)
    )
    people = []
    for user in users:
        session = SessionStore()
        session[SESSION_KEY] = str(user.pk)
        session[BACKEND_SESSION_KEY] = "django.contrib.auth.backends.ModelBackend"
        session[HASH_SESSION_KEY] = user.get_session_auth_hash()
        session.create()
        people.append((user.pk, session.session_key))
    return people, [clan.pk for clan in clans]


def delete_people(session_keys: list[str]) -> None:
    from django.contrib.sessions.models import Session

    from apps.clans.models import Clan, ClanMembership
    from apps.users.models import User

    Session.objects.filter(session_key__in=session_keys).delete()
    ClanMembership.objects.filter(clan__slug__startswith=f"{PREFIX}-").delete()
    Clan.objects.filter(slug__startswith=f"{PREFIX}-").delete()
    User.objects.filter(username__startswith=PREFIX).delete()


# --- Measuring the server ------------------------------------------------------------------------


def worker_memory(master: int) -> dict[int, float]:
    """Memory of each uvicorn worker in MB: what it alone uses plus its part of what is shared."""
    memory = {}
    children = Path(f"/proc/{master}/task/{master}/children").read_text().split()
    for pid in children or [str(master)]:
        command = Path(f"/proc/{pid}/cmdline").read_text()
        if "resource_tracker" in command:
            continue
        for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
            if line.startswith("Pss:"):
                memory[int(pid)] = int(line.split()[1]) / 1024
    return memory


class ConnectionCounter(threading.Thread):
    """Samples how many connections others have to our database."""

    def __init__(self):
        super().__init__(daemon=True)
        self.peak = self.now = 0
        self.stopping = threading.Event()

    def run(self) -> None:
        from django.db import connection

        with connection.cursor() as cursor:
            while not self.stopping.wait(0.05):
                cursor.execute(
                    "SELECT count(*) FROM pg_stat_activity"
                    " WHERE datname = current_database() AND pid <> pg_backend_pid()"
                )
                self.now = cursor.fetchone()[0]
                self.peak = max(self.peak, self.now)

    def reset(self) -> None:
        self.peak = self.now


# --- The streams ---------------------------------------------------------------------------------


class Client:
    """One browser tab. Speaks HTTP by hand, so that hundreds of them cost little here."""

    def __init__(self, url: str, session_key: str, delays: list[float]):
        self.address = urlsplit(url)
        self.session_key = session_key
        self.delays = delays
        self.writer: asyncio.StreamWriter | None = None
        self.reader_task: asyncio.Task | None = None

    async def open(self) -> float:
        """Returns how long it took until the stream was open."""
        start = time.perf_counter()
        reader, self.writer = await asyncio.open_connection(
            self.address.hostname, self.address.port
        )
        self.writer.write(
            f"GET /api/realtime/stream HTTP/1.1\r\nHost: {self.address.netloc}\r\n"
            f"Cookie: sessionid={self.session_key}\r\n\r\n".encode()
        )
        status = await reader.readline()
        if b" 200 " not in status:
            raise RuntimeError(f"stream refused: {status!r}")
        while b": connected" not in await reader.readline():
            pass
        self.reader_task = asyncio.create_task(self._read(reader))
        return time.perf_counter() - start

    async def _read(self, reader: asyncio.StreamReader) -> None:
        while line := await reader.readline():
            if line.startswith(b"data: ") and b"sent_at" in line:
                self.delays.append(time.time() - json.loads(line[6:])["sent_at"])

    @property
    def is_open(self) -> bool:
        return self.reader_task is not None and not self.reader_task.done()

    async def close(self) -> None:
        if self.reader_task is not None:
            self.reader_task.cancel()
        if self.writer is not None:
            self.writer.close()


async def open_all(clients: list[Client]) -> tuple[list[float], list[BaseException]]:
    async with asyncio.timeout(OPEN_TIMEOUT):
        results = await asyncio.gather(*(c.open() for c in clients), return_exceptions=True)
    return (
        [r for r in results if not isinstance(r, BaseException)],
        [r for r in results if isinstance(r, BaseException)],
    )


class NormalRequests:
    """Asks for one person's own data, ten times a second, as ordinary visitors would."""

    def __init__(self, url: str, session_key: str):
        self.url = f"{url}/api/clans/me"
        self.cookies = {"sessionid": session_key}
        self.times: list[float] = []
        self.failures = 0
        self.paused = False

    async def run(self) -> None:
        import httpx

        async with httpx.AsyncClient(cookies=self.cookies, timeout=30) as client:
            while True:
                if self.paused:
                    await asyncio.sleep(0.1)
                    continue
                start = time.perf_counter()
                try:
                    ok = (await client.get(self.url)).status_code == 200
                except httpx.HTTPError:
                    ok = False
                if ok:
                    self.times.append(time.perf_counter() - start)
                else:
                    self.failures += 1
                await asyncio.sleep(0.1)

    def report(self) -> str:
        text = f"{summary(self.times)}, {self.failures} failed"
        self.times, self.failures = [], 0
        return text


async def measure(args, people: list[tuple[int, str]], clan_ids: list[int]) -> bool:
    from apps.realtime.publisher import clan_channel, publish_many, user_channel

    delays: list[float] = []
    clients = [Client(args.url, key, delays) for _, key in people]
    database = ConnectionCounter()
    database.start()
    normal = NormalRequests(args.url, people[0][1])
    normal_task = asyncio.create_task(normal.run())
    await asyncio.sleep(2)
    print(f"Normal requests before:   {normal.report()}")
    print(f"Memory before (MB):       {worker_memory(args.pid)}")

    async def burst(name: str) -> bool:
        database.reset()
        start = time.perf_counter()
        opened, errors = await open_all(clients)
        print(f"{name}: {len(opened)} open in {time.perf_counter() - start:.1f} s, {errors[:3]}")
        print(f"  time to open:           {summary(opened)}")
        print(f"  peak DB connections:    {database.peak}")
        print(f"  normal requests:        {normal.report()}")
        return not errors

    async def deliver(name: str, channels: list[str], expected: int) -> bool:
        delays.clear()
        for _ in range(ROUNDS):
            await asyncio.to_thread(publish_many, channels, "load.test", {"sent_at": time.time()})
            await asyncio.sleep(0.25)
        await asyncio.sleep(1)
        print(f"{name}: {summary(delays)}, {len(delays)} of {expected * ROUNDS} arrived")
        return len(delays) == expected * ROUNDS and max(delays) < 1

    ok = await burst("Burst")
    await asyncio.sleep(2)
    database.reset()
    await asyncio.sleep(args.idle)
    still_open = sum(client.is_open for client in clients)
    print(f"Idle for {args.idle} s: {still_open} of {len(clients)} still open")
    print(f"  memory (MB):            {worker_memory(args.pid)}")
    print(f"  DB connections:         {database.now} now, peak {database.peak}")
    print(f"  normal requests:        {normal.report()}")
    normal.paused = True
    await asyncio.sleep(1)
    database.reset()
    await asyncio.sleep(2)
    print(f"  DB connections held by the streams alone: {database.peak}")
    ok &= database.peak == 0
    normal.paused = False
    ok &= still_open == len(clients)
    ok &= await deliver("Delay, one clan", [clan_channel(clan_ids[0])], min(CLAN_SIZE, len(people)))
    everyone = [user_channel(pk) for pk, _ in people]
    ok &= await deliver("Delay, everyone at once", everyone, len(people))
    print(f"  normal requests:        {normal.report()}")

    await asyncio.gather(*(client.close() for client in clients))
    ok &= await burst("Everybody reconnects")
    await asyncio.gather(*(client.close() for client in clients))
    await asyncio.sleep(2)
    print(f"All closed, memory (MB):  {worker_memory(args.pid)}")
    normal_task.cancel()
    database.stopping.set()
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--pid", type=int, required=True, help="process id of uvicorn itself")
    parser.add_argument("--streams", type=int, default=500)
    parser.add_argument("--idle", type=int, default=25, help="seconds; a keep-alive is 20")
    args = parser.parse_args()

    # Python looks for modules beside the script, not in the directory it is started from.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import django

    django.setup()
    from django.conf import settings
    from django.db import connection

    if not settings.DEBUG:
        print("Refusing to run without DEBUG: this creates users.")
        return 2
    delete_people([])  # left over from a run that was interrupted
    people, clan_ids = create_people(args.streams)
    connection.close()  # or it would be counted as one of the server's
    try:
        ok = asyncio.run(measure(args, people, clan_ids))
    finally:
        delete_people([key for _, key in people])
    print("RESULT: OK" if ok else "RESULT: FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
