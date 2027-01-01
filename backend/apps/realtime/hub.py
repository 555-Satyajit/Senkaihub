"""Every open stream of this process, fed by one Valkey subscription.

Everything here runs on the event loop and never touches the database.
"""

import asyncio
import json
import logging
import random
from collections import deque
from uuid import uuid4

from asgiref.sync import sync_to_async
from django.conf import settings
from redis.exceptions import RedisError

from apps.realtime import link as valkey_link
from apps.realtime import registry
from apps.realtime.publisher import ACCESS_CHANGED, REPLACED

logger = logging.getLogger(__name__)

SUBSCRIBE_TIMEOUT = 5  # seconds
# Streams of one process that may use the database at once while they open. After a deploy
# everybody reconnects together, and PostgreSQL allows about 100 connections in total.
OPENING_AT_ONCE = 10
# A comment keeps proxies happy but is invisible to the page, which needs the event to tell a
# dead connection from a quiet one.
KEEP_ALIVE = b": keep-alive\nevent: ping\ndata: {}\n\n"

_random = random.SystemRandom()


class RealtimeUnavailable(Exception):
    """Valkey can't be reached, so no stream can open."""


def encode(type: str, data) -> bytes:
    return f"event: {type}\ndata: {json.dumps(data)}\n\n".encode()


class Stream:
    """One browser's connection: the events that wait for it, up to a limit."""

    def __init__(self, user_id: int):
        self.id = uuid4().hex
        self.user_id = user_id
        self.channels: set[str] = set()
        self.closed = False
        # The task that sends to the browser. Cancelled when the browser doesn't keep up.
        self.task: asyncio.Task | None = None
        self.timer: asyncio.TimerHandle | None = None
        self._pending: deque[bytes] = deque()
        self._wake = asyncio.Event()

    def push(self, chunk: bytes) -> bool:
        """Queue a chunk; False when the queue is full."""
        if len(self._pending) >= settings.REALTIME_QUEUE_SIZE:
            return False
        self._pending.append(chunk)
        self._wake.set()
        return True

    def finish(self) -> None:
        """Take no more events. What is queued still goes out."""
        self.closed = True
        self._wake.set()

    def give_up(self) -> None:
        """Stop sending right away."""
        self._pending.clear()
        self.finish()
        if self.task is not None:
            self.task.cancel()

    async def next_chunk(self) -> bytes | None:
        """The next event, a keep-alive after a quiet while, or None at the end."""
        while not self._pending:
            if self.closed:
                return None
            self._wake.clear()
            try:
                await asyncio.wait_for(self._wake.wait(), settings.REALTIME_KEEPALIVE_SECONDS)
            except TimeoutError:
                return KEEP_ALIVE
        return self._pending.popleft()


class _Channel:
    def __init__(self, ready: asyncio.Future[bool]):
        self.ready = ready
        self.streams: set[Stream] = set()


class Hub:
    def __init__(self):
        self.loop = asyncio.get_running_loop()
        self.opening = asyncio.Semaphore(OPENING_AT_ONCE)
        self._channels: dict[str, _Channel] = {}
        self._streams: set[Stream] = set()
        self._link: valkey_link.Link | None = None
        self._connecting = asyncio.Lock()
        self._background: set[asyncio.Task] = set()

    def open(self, user_id: int) -> Stream:
        """A new stream without channels. It closes by itself after about half an hour, at a
        different time for everyone."""
        stream = Stream(user_id)
        self._streams.add(stream)
        jitter = settings.REALTIME_STREAM_JITTER_SECONDS
        lifetime = settings.REALTIME_STREAM_SECONDS + _random.uniform(-jitter, jitter)
        stream.timer = self.loop.call_later(lifetime, self.close, stream)
        return stream

    async def subscribe(self, stream: Stream, channel: str) -> None:
        """Returns once every event published from now on will reach the stream."""
        link = await self._connected()
        if stream.closed:
            return
        entry = self._channels.get(channel)
        if entry is None:
            entry = self._channels[channel] = _Channel(link.subscribe(channel))
        entry.streams.add(stream)
        stream.channels.add(channel)
        try:
            # Shielded: others may wait for the same subscription.
            ready = await asyncio.wait_for(asyncio.shield(entry.ready), SUBSCRIBE_TIMEOUT)
        except TimeoutError:
            ready = False
        if not ready:
            raise RealtimeUnavailable

    async def register(self, stream: Stream) -> None:
        """Count the stream towards its user's limit."""
        if stream.closed:
            return
        await self._in_thread(registry.register, stream.user_id, stream.id)
        if stream.closed:  # meanwhile, so the forget may have come first
            self._in_thread(registry.forget, stream.user_id, stream.id)

    def close(self, stream: Stream) -> None:
        """Nothing published from now on reaches the stream. Safe to call twice."""
        if stream not in self._streams:
            return
        self._streams.discard(stream)
        for channel in stream.channels:
            entry = self._channels.get(channel)
            if entry is None:
                continue
            entry.streams.discard(stream)
            if not entry.streams:
                del self._channels[channel]
                if self._link is not None:
                    self._link.unsubscribe(channel)
        if stream.timer is not None:
            stream.timer.cancel()
        stream.finish()
        self._in_thread(registry.forget, stream.user_id, stream.id)

    async def _connected(self) -> valkey_link.Link:
        async with self._connecting:
            if self._link is None:
                try:
                    connection = await valkey_link.open_connection()
                except (RedisError, OSError, TimeoutError) as exc:
                    raise RealtimeUnavailable from exc
                self._link = valkey_link.Link(connection, self._dispatch, self._lost)
            return self._link

    def _lost(self) -> None:
        """Events may have been missed, an access_changed among them, so no stream can be trusted
        to have the right channels any more. The browsers reconnect."""
        self._link = None
        self._channels.clear()
        for stream in list(self._streams):
            self.close(stream)

    def _dispatch(self, channel: str, raw: bytes) -> None:
        entry = self._channels.get(channel)
        if entry is None:
            return
        try:
            event = json.loads(raw)
            type, data = event["type"], event["data"]
            only = data["stream"] if type == REPLACED else None
        except (ValueError, KeyError, TypeError):
            logger.warning("Ignored a malformed event on %s", channel.rpartition(":")[0])
            return
        chunk = encode(type, {} if type == REPLACED else data)
        for stream in list(entry.streams):
            if only is not None and stream.id != only:
                continue
            if not stream.push(chunk):
                self.close(stream)
                stream.give_up()
            elif type in (ACCESS_CHANGED, REPLACED):
                self.close(stream)

    def _in_thread(self, func, *args) -> asyncio.Task:
        # A task has a context of its own, and the cache's Valkey connection goes with it.
        # Otherwise every stream would hold on to one for as long as it lives.
        task = self.loop.create_task(sync_to_async(func, thread_sensitive=False)(*args))
        self._background.add(task)
        task.add_done_callback(self._background.discard)
        return task


_hub: Hub | None = None


def get_hub() -> Hub:
    """This process's hub. A new event loop, as each async test has, gets a new one."""
    global _hub
    if _hub is None or _hub.loop is not asyncio.get_running_loop():
        _hub = Hub()
    return _hub
