"""One Valkey connection that subscribes to channels.

Not redis-py's PubSub, which reconnects and subscribes again by itself: events sent in between
would be lost without anyone knowing. This one reports the loss.
"""

import asyncio
import logging
from collections import deque
from collections.abc import Callable

from django.conf import settings
from redis.asyncio.connection import ConnectionPool
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

CONNECT_TIMEOUT = 5  # seconds
PING_SECONDS = 15
# Several pings without an answer: the connection is dead even if the socket looks open.
SILENCE_SECONDS = 40


async def open_connection():
    """A connected Valkey connection of our own, outside any pool."""
    pool = ConnectionPool.from_url(
        settings.REALTIME_VALKEY_URL,
        protocol=2,
        socket_connect_timeout=CONNECT_TIMEOUT,
        socket_timeout=CONNECT_TIMEOUT,
    )
    connection = pool.make_connection()
    await connection.connect()
    return connection


class Link:
    """Commands go out in the order they were asked for, by one task; another one reads."""

    def __init__(
        self, connection, on_message: Callable[[str, bytes], None], on_lost: Callable[[], None]
    ):
        self._connection = connection
        self._on_message = on_message
        self._on_lost = on_lost
        self._commands: asyncio.Queue[tuple[str, ...]] = asyncio.Queue()
        self._waiting: deque[asyncio.Future[bool]] = deque()  # one per SUBSCRIBE, in order
        self._closed = False
        self._task = asyncio.create_task(self._run())

    def subscribe(self, channel: str) -> asyncio.Future[bool]:
        """Resolves to True once events on the channel arrive, False if the connection is lost."""
        ready = asyncio.get_running_loop().create_future()
        if self._closed:
            ready.set_result(False)
        else:
            self._waiting.append(ready)
            self._commands.put_nowait(("SUBSCRIBE", channel))
        return ready

    def unsubscribe(self, channel: str) -> None:
        self._commands.put_nowait(("UNSUBSCRIBE", channel))

    async def _run(self) -> None:
        try:
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(self._read())
                tasks.create_task(self._write())
        except* (RedisError, OSError, TimeoutError) as errors:
            logger.warning("Lost the realtime Valkey connection: %s", errors.exceptions[0])
        except* Exception:
            logger.exception("The realtime Valkey connection failed")
        finally:
            self._closed = True
            for ready in self._waiting:
                if not ready.done():
                    ready.set_result(False)
            self._waiting.clear()
            self._on_lost()
            await self._connection.disconnect(nowait=True)

    async def _write(self) -> None:
        while True:
            try:
                command = await asyncio.wait_for(self._commands.get(), PING_SECONDS)
            except TimeoutError:
                command = ("PING",)
            await self._connection.send_command(*command, check_health=False)

    async def _read(self) -> None:
        while True:
            reply = await self._connection.read_response(timeout=SILENCE_SECONDS)
            if not isinstance(reply, list):
                continue  # the answer to a ping while subscribed to nothing
            kind = reply[0]
            if kind == b"message":
                self._on_message(reply[1].decode(), reply[2])
            elif kind == b"subscribe":
                ready = self._waiting.popleft()
                if not ready.done():
                    ready.set_result(True)
