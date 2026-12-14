"""Soul Shard / view write-behind paths, run against an in-memory Valkey fake."""

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.posts import shard_store
from apps.posts.models import CommentSoulShard, Post, PostCategory, PostComment, SoulShard
from apps.posts.selectors import list_feed_posts, list_post_comments
from apps.posts.services import add_comment, toggle_comment_soul_shard, toggle_soul_shard
from apps.posts.tasks import (
    flush_comment_soul_shards_task,
    flush_post_views_task,
    flush_soul_shards_task,
)
from apps.posts.tests.fake_valkey import FakeValkey
from common.ip_hash import hash_ip

User = get_user_model()


@pytest.fixture
def valkey(monkeypatch):
    fake = FakeValkey()
    monkeypatch.setattr(shard_store, "get_client", lambda: fake)
    return fake


@pytest.fixture
def users(db):
    return [
        User.objects.create_user(username=f"u{i}", email=f"u{i}@example.com", password="pw")
        for i in range(3)
    ]


@pytest.fixture
def post(users):
    category = PostCategory.objects.create(name="Anime", slug="anime")
    return Post.objects.create(author=users[0], category=category, title="Hello")


def test_unshard_then_reshard_by_last_sharder_is_not_undone_by_stale_db(valkey, users, post):
    alice = users[1]
    SoulShard.objects.create(post=post, user=alice)  # persisted earlier; flush has not run since

    assert toggle_soul_shard(alice, post.public_id) == {"sharded": False, "likes_count": 0}
    # The set is now empty of users but must survive, or the next toggle re-reads the stale DB.
    assert toggle_soul_shard(alice, post.public_id) == {"sharded": True, "likes_count": 1}
    assert toggle_soul_shard(users[2], post.public_id) == {"sharded": True, "likes_count": 2}


def test_comment_unshard_then_reshard_is_not_undone_by_stale_db(valkey, users, post):
    alice = users[1]
    comment = add_comment(users[0], post.public_id, "First")
    CommentSoulShard.objects.create(comment=comment, user=alice)

    assert toggle_comment_soul_shard(alice, comment.id)["sharded"] is False
    assert toggle_comment_soul_shard(alice, comment.id) == {"sharded": True, "likes_count": 1}


def test_feed_shows_pending_shards_before_flush(valkey, users, post):
    toggle_soul_shard(users[1], post.public_id)

    mine = list_feed_posts(viewer=users[1])["items"][0]
    theirs = list_feed_posts(viewer=users[2])["items"][0]
    assert (mine["likes_count"], mine["is_sharded"]) == (1, True)
    assert (theirs["likes_count"], theirs["is_sharded"]) == (1, False)


def test_comment_page_cache_does_not_leak_one_viewers_shards(valkey, users, post):
    comment = add_comment(users[0], post.public_id, "Shard me")
    toggle_comment_soul_shard(users[1], comment.id)

    first = list_post_comments(users[1], post.public_id)["items"][0]  # fills the page cache
    second = list_post_comments(users[2], post.public_id)["items"][0]
    anon = list_post_comments(None, post.public_id)["items"][0]
    assert first["is_sharded"] is True
    assert second["is_sharded"] is False
    assert anon["is_sharded"] is False
    assert first["like_count"] == second["like_count"] == anon["like_count"] == 1


def test_flush_persists_shards_without_the_sentinel(valkey, users, post):
    toggle_soul_shard(users[1], post.public_id)
    toggle_soul_shard(users[2], post.public_id)

    assert flush_soul_shards_task() == 1
    post.refresh_from_db()
    assert post.likes_count == 2
    assert set(SoulShard.objects.values_list("user_id", flat=True)) == {users[1].id, users[2].id}


def test_flush_skips_deleted_post_without_losing_the_batch(valkey, users, post):
    other = Post.objects.create(author=users[0], category=post.category, title="Other")
    toggle_soul_shard(users[1], post.public_id)
    toggle_soul_shard(users[1], other.public_id)
    other.delete()

    assert flush_soul_shards_task() == 2  # the deleted post is cleaned up, not retried forever
    post.refresh_from_db()
    assert post.likes_count == 1
    assert not valkey.exists(shard_store.post_key(other.id))
    assert not valkey.exists(shard_store.DIRTY_POSTS)


def test_flush_requeues_a_failing_id_and_keeps_the_rest(valkey, users, post, monkeypatch):
    other = Post.objects.create(author=users[0], category=post.category, title="Other")
    toggle_soul_shard(users[1], post.public_id)
    toggle_soul_shard(users[1], other.public_id)

    real_members = shard_store.members

    def members(r, key):
        if key == shard_store.post_key(other.id):
            raise RuntimeError("boom")
        return real_members(r, key)

    monkeypatch.setattr(shard_store, "members", members)
    assert flush_soul_shards_task() == 1
    post.refresh_from_db()
    assert post.likes_count == 1
    assert valkey.smembers(shard_store.DIRTY_POSTS) == {str(other.id).encode()}


def test_flush_ignores_users_deleted_since_sharding(valkey, users, post):
    toggle_soul_shard(users[1], post.public_id)
    toggle_soul_shard(users[2], post.public_id)
    users[2].delete()

    assert flush_soul_shards_task() == 1
    post.refresh_from_db()
    assert post.likes_count == 1


def test_comment_flush_and_view_flush(valkey, users, post):
    comment = add_comment(users[0], post.public_id, "Hi")
    toggle_comment_soul_shard(users[1], comment.id)
    assert flush_comment_soul_shards_task() == 1
    assert PostComment.objects.get(pk=comment.id).like_count == 1

    client = Client(REMOTE_ADDR="203.0.113.7")
    assert client.post(f"/api/posts/{post.public_id}/view").status_code == 204
    assert client.post(f"/api/posts/{post.public_id}/view").status_code == 204  # deduped
    assert flush_post_views_task() == 1
    post.refresh_from_db()
    assert post.views_count == 1


def test_anonymous_view_dedup_is_keyed_by_ip_hmac(valkey, post):
    for ip in ("203.0.113.7", "203.0.113.7", "203.0.113.8"):
        assert Client(REMOTE_ADDR=ip).post(f"/api/posts/{post.public_id}/view").status_code == 204
    assert flush_post_views_task() == 1
    post.refresh_from_db()
    assert post.views_count == 2  # one per IP
    view_keys = {k for k in valkey.data if k.startswith(f"view:{post.id}:".encode())}
    assert view_keys == {
        f"view:{post.id}:ip:{hash_ip(ip)}".encode() for ip in ("203.0.113.7", "203.0.113.8")
    }
