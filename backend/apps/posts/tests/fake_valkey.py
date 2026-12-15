"""In-memory stand-in for the raw Valkey client used by apps.posts.shard_store.

Covers only the commands the posts app uses. Values come back as bytes, like the real client.
"""

import random
import time


def _b(value) -> bytes:
    return value if isinstance(value, bytes) else str(value).encode()


class FakeValkey:
    def __init__(self):
        self.data: dict[bytes, object] = {}
        self.ttl: dict[bytes, int] = {}
        self._last_stream_id = (0, 0)

    def _set(self, key) -> set:
        return self.data.setdefault(_b(key), set())

    def _prune(self, key):
        # Valkey deletes a set when its last member is removed.
        if self.data.get(_b(key)) == set():
            del self.data[_b(key)]

    def exists(self, key):
        return int(_b(key) in self.data)

    def delete(self, *keys):
        return sum(1 for k in keys if self.data.pop(_b(k), None) is not None)

    def sadd(self, key, *members):
        s = self._set(key)
        before = len(s)
        s.update(_b(m) for m in members)
        return len(s) - before

    def srem(self, key, *members):
        s = self.data.get(_b(key), set())
        removed = sum(1 for m in members if _b(m) in s)
        s.difference_update(_b(m) for m in members)
        self._prune(key)
        return removed

    def scard(self, key):
        return len(self.data.get(_b(key), set()))

    def sismember(self, key, member):
        return int(_b(member) in self.data.get(_b(key), set()))

    def smembers(self, key):
        return set(self.data.get(_b(key), set()))

    def spop(self, key, count):
        s = self.data.get(_b(key), set())
        picked = random.sample(sorted(s), min(count, len(s)))
        s.difference_update(picked)
        self._prune(key)
        return picked

    def set(self, key, value, nx=False, ex=None):
        if nx and _b(key) in self.data:
            return None
        self.data[_b(key)] = _b(value)
        return True

    def incrby(self, key, amount):
        value = int(self.data.get(_b(key), b"0")) + amount
        self.data[_b(key)] = _b(value)
        return value

    def incr(self, key):
        return self.incrby(key, 1)

    def getdel(self, key):
        return self.data.pop(_b(key), None)

    def expire(self, key, seconds):
        if _b(key) not in self.data:
            return 0
        self.ttl[_b(key)] = seconds
        return 1

    def xadd(self, key, fields, id="*", maxlen=None, approximate=True):
        millis = int(time.time() * 1000)
        last_ms, last_seq = self._last_stream_id
        seq = last_seq + 1 if millis <= last_ms else 0
        millis = max(millis, last_ms)
        self._last_stream_id = (millis, seq)
        entry_id = _b(f"{millis}-{seq}")
        stream = self.data.setdefault(_b(key), [])
        stream.append((entry_id, {_b(k): _b(v) for k, v in fields.items()}))
        if maxlen is not None and len(stream) > maxlen:
            del stream[: len(stream) - maxlen]
        return entry_id

    def xrange(self, key, min="-", max="+"):
        def parse(entry_id):
            ms, seq = entry_id.decode().split("-")
            return int(ms), int(seq)

        low = (0, 0) if min == "-" else parse(_b(min))
        high = None if max == "+" else parse(_b(max))
        return [
            (entry_id, fields)
            for entry_id, fields in self.data.get(_b(key), [])
            if parse(entry_id) >= low and (high is None or parse(entry_id) <= high)
        ]

    def pipeline(self):
        return _Pipeline(self)


class _Pipeline:
    def __init__(self, client):
        self.client = client
        self.calls = []

    def __getattr__(self, name):
        def queue(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            return self

        return queue

    def execute(self):
        return [getattr(self.client, name)(*a, **kw) for name, a, kw in self.calls]
