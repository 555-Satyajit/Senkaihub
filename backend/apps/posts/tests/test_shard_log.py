from datetime import UTC, datetime, timedelta

import pytest
from django.test import Client

from apps.posts import shard_store
from apps.posts.models import Post, PostCategory
from apps.posts.selectors import shard_events
from apps.posts.tests.fake_valkey import FakeValkey
from apps.users.tests.factories import UserFactory
from common.ip_hash import hash_ip

pytestmark = pytest.mark.django_db

CLIENT_IP = "203.0.113.9"


@pytest.fixture
def valkey(monkeypatch):
    fake = FakeValkey()
    monkeypatch.setattr(shard_store, "get_client", lambda: fake)
    return fake


@pytest.fixture
def post():
    category = PostCategory.objects.create(name="Anime", slug="anime")
    return Post.objects.create(author=UserFactory(), category=category, title="Hello")


def _shard(user, post):
    client = Client(REMOTE_ADDR=CLIENT_IP)
    client.force_login(user)
    return client.post(f"/api/posts/{post.public_id}/shard")


def test_shard_toggle_writes_one_stream_entry_with_a_hashed_ip(valkey, post):
    fan = UserFactory()
    before = datetime.now(tz=UTC) - timedelta(seconds=1)

    assert _shard(fan, post).json() == {"sharded": True, "likes_count": 1}
    assert _shard(fan, post).json() == {"sharded": False, "likes_count": 0}

    stream = valkey.data[shard_store.shard_log_key(post.id).encode()]
    assert len(stream) == 2
    _, fields = stream[0]
    ip_hash = hash_ip(CLIENT_IP).encode()
    assert fields == {b"user": str(fan.id).encode(), b"ip": ip_hash, b"op": b"add"}
    assert CLIENT_IP not in repr(stream)

    events = shard_events(post.id, since=before)
    assert [(e.user_id, e.ip_hash, e.op) for e in events] == [
        (fan.id, hash_ip(CLIENT_IP), "add"),
        (fan.id, hash_ip(CLIENT_IP), "remove"),
    ]
    assert all(e.at >= before for e in events)
    assert shard_events(post.id, since=datetime.now(tz=UTC) + timedelta(minutes=1)) == []


def test_stream_is_capped_and_expires(valkey, post):
    _shard(UserFactory(), post)
    key = shard_store.shard_log_key(post.id).encode()
    assert valkey.ttl[key] == 30 * 24 * 60 * 60

    calls = []
    real_xadd = valkey.xadd

    def spy(*args, **kwargs):
        calls.append(kwargs)
        return real_xadd(*args, **kwargs)

    valkey.xadd = spy
    _shard(UserFactory(), post)
    assert calls == [{"maxlen": 5000, "approximate": True}]


def test_valkey_error_while_logging_does_not_change_the_toggle_response(valkey, post, caplog):
    def broken_pipeline():
        raise ConnectionError("valkey down")

    valkey.pipeline = broken_pipeline
    res = _shard(UserFactory(), post)

    assert res.status_code == 200
    assert res.json() == {"sharded": True, "likes_count": 1}
    assert "Could not log shard event" in caplog.text


def test_sync_path_without_valkey_skips_the_log(monkeypatch, post):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    called = []
    monkeypatch.setattr(shard_store, "log_shard_event", lambda *a, **k: called.append(a))

    assert _shard(UserFactory(), post).json() == {"sharded": True, "likes_count": 1}
    assert called == []
    assert shard_events(post.id, since=datetime.now(tz=UTC) - timedelta(days=1)) == []


def test_shard_events_respects_a_sub_millisecond_since(valkey, post):
    key = shard_store.shard_log_key(post.id)
    valkey.data[key.encode()] = [
        (b"1797292800000-0", {b"user": b"1", b"ip": b"h", b"op": b"add"}),
        (b"1797292800001-0", {b"user": b"2", b"ip": b"h", b"op": b"add"}),
    ]
    exact = datetime.fromtimestamp(1797292800, tz=UTC)
    assert [e.user_id for e in shard_events(post.id, since=exact)] == [1, 2]
    between = exact + timedelta(microseconds=500)
    assert [e.user_id for e in shard_events(post.id, since=between)] == [2]
