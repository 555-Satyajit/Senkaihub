"""A Valkey in memory that also delivers what is published, to the hub's own connection."""

import asyncio

from redis.exceptions import ConnectionError

from apps.posts.tests.fake_valkey import FakeValkey, _b


class FakeBroker(FakeValkey):
    def __init__(self):
        super().__init__()
        self.connections: list[FakeConnection] = []
        self.is_down = False

    def publish(self, channel, message):
        super().publish(channel, message)
        for connection in self.connections:
            connection.deliver(channel, _b(message))
        return len(self.connections)

    async def open_connection(self):
        """Replaces apps.realtime.link.open_connection."""
        if self.is_down:
            raise ConnectionError("down")
        connection = FakeConnection()
        self.connections.append(connection)
        return connection

    def go_down(self):
        self.is_down = True
        for connection in self.connections:
            connection.replies.put_nowait(ConnectionError("lost"))


class FakeConnection:
    def __init__(self):
        self.loop = asyncio.get_running_loop()
        self.replies: asyncio.Queue = asyncio.Queue()
        self.subscribed: set[str] = set()

    async def send_command(self, command, *args, **kwargs):
        if command == "PING":
            self.replies.put_nowait(b"PONG")
            return
        channel = args[0]
        if command == "SUBSCRIBE":
            self.subscribed.add(channel)
        else:
            self.subscribed.discard(channel)
        self.replies.put_nowait([command.lower().encode(), channel.encode(), 1])

    async def read_response(self, timeout):
        reply = await asyncio.wait_for(self.replies.get(), timeout)
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def disconnect(self, nowait=False):
        self.subscribed.clear()

    def deliver(self, channel, message):
        # Events are published from other threads too.
        self.loop.call_soon_threadsafe(self._deliver, channel, message)

    def _deliver(self, channel, message):
        if channel in self.subscribed:
            self.replies.put_nowait([b"message", channel.encode(), message])
