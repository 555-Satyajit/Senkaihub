"""In-memory stand-in for the raw Valkey client used by apps.posts.shard_store.

Covers only the commands the posts app uses. Values come back as bytes, like the real client.
"""

import random


def _b(value) -> bytes:
    return value if isinstance(value, bytes) else str(value).encode()


class FakeValkey:
    def __init__(self):
        self.data: dict[bytes, object] = {}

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
