import json

import pytest
from django.core.cache import cache

from apps.media import storage
from apps.posts import shard_store
from apps.posts.tests.fake_valkey import FakeValkey


class FakeR2:
    """In-memory stand-in for apps.media.storage's R2 calls, so tests never hit the network."""

    def __init__(self):
        self.objects: dict[str, bytes] = {}  # the public bucket
        self.private: dict[str, bytes] = {}
        self.meta: dict[str, dict] = {}

    def _bucket(self, private):
        if private:
            storage.private_bucket()  # raises when there is none, as the real calls do
        return self.private if private else self.objects

    def presigned_put_url(self, key, *, content_type, content_length, expires_in, private=False):
        self._bucket(private)
        folder = "put-private" if private else "put"
        return f"https://r2.test/{folder}/{key}?type={content_type}&length={content_length}"

    def presigned_private_url(self, key, *, expires_in, filename=""):
        self._bucket(True)
        return f"https://r2.test/private/{key}?expires={expires_in}"

    def download(self, key, *, max_bytes, private=False):
        objects = self._bucket(private)
        if key not in objects:
            raise storage.ObjectMissing(key)
        if len(objects[key]) > max_bytes:
            raise storage.ObjectTooLarge(key)
        return objects[key]

    def upload(self, key, data, *, content_type, cache_control, private=False):
        self._bucket(private)[key] = data if isinstance(data, bytes) else data.read()
        self.meta[key] = {"content_type": content_type, "cache_control": cache_control}

    def delete(self, key, *, private=False):
        self._bucket(private).pop(key, None)


@pytest.fixture
def fake_r2(monkeypatch, settings):
    settings.R2_PUBLIC_BASE_URL = "https://media.test"
    fake = FakeR2()
    names = ("presigned_put_url", "presigned_private_url", "download", "upload", "delete")
    for name in names:
        monkeypatch.setattr(storage, name, getattr(fake, name))
    return fake


@pytest.fixture
def fake_valkey(monkeypatch):
    fake = FakeValkey()
    monkeypatch.setattr(shard_store, "get_client", lambda: fake)
    return fake


class Published:
    """The events that reached Valkey, as (channel, type, data)."""

    def __init__(self, valkey):
        self.valkey = valkey

    def __call__(self) -> list[tuple[str, str, dict]]:
        events = [(channel, json.loads(message)) for channel, message in self.valkey.published]
        return [(channel, event["type"], event["data"]) for channel, event in events]

    def clear(self) -> None:
        self.valkey.published.clear()


@pytest.fixture
def published(fake_valkey):
    return Published(fake_valkey)


@pytest.fixture(autouse=True)
def _clear_cache():
    # Profiles are cached by username; the DB rolls back between tests but the cache does not.
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def clan_focus(db):
    """The tag a clan gets without a choice. Migrations, which add it, don't run in tests."""
    from apps.clans.tests.factories import ClanFocusFactory

    return ClanFocusFactory()
