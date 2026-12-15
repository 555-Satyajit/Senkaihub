import pytest
from django.core.cache import cache

from apps.media import storage
from apps.posts import shard_store
from apps.posts.tests.fake_valkey import FakeValkey


class FakeR2:
    """In-memory stand-in for apps.media.storage's R2 calls, so tests never hit the network."""

    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.meta: dict[str, dict] = {}

    def presigned_put_url(self, key, *, content_type, content_length, expires_in):
        return f"https://r2.test/put/{key}?type={content_type}&length={content_length}"

    def download(self, key, *, max_bytes):
        if key not in self.objects:
            raise storage.ObjectMissing(key)
        if len(self.objects[key]) > max_bytes:
            raise storage.ObjectTooLarge(key)
        return self.objects[key]

    def upload(self, key, data, *, content_type, cache_control):
        self.objects[key] = data
        self.meta[key] = {"content_type": content_type, "cache_control": cache_control}

    def delete(self, key):
        self.objects.pop(key, None)


@pytest.fixture
def fake_r2(monkeypatch, settings):
    settings.R2_PUBLIC_BASE_URL = "https://media.test"
    fake = FakeR2()
    for name in ("presigned_put_url", "download", "upload", "delete"):
        monkeypatch.setattr(storage, name, getattr(fake, name))
    return fake


@pytest.fixture
def fake_valkey(monkeypatch):
    fake = FakeValkey()
    monkeypatch.setattr(shard_store, "get_client", lambda: fake)
    return fake


@pytest.fixture(autouse=True)
def _clear_cache():
    # Profiles are cached by username; the DB rolls back between tests but the cache does not.
    cache.clear()
    yield
    cache.clear()
