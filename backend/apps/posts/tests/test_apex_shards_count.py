"""Tests for Post.apex_shards_count (non-self Soul Shards counter)."""

import importlib

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from apps.posts import shard_store
from apps.posts.admin import PostAdmin
from apps.posts.models import Post, PostCategory, SoulShard
from apps.posts.services import toggle_soul_shard
from apps.posts.tasks import flush_soul_shards_task
from apps.posts.tests.fake_valkey import FakeValkey

User = get_user_model()


@pytest.fixture
def users(db):
    return [
        User.objects.create_user(
            username=f"apex_u{i}", email=f"apex_u{i}@example.com", password="pw"
        )
        for i in range(3)
    ]


@pytest.fixture
def post(users):
    category = PostCategory.objects.create(name="Art", slug="art-apex-test")
    return Post.objects.create(author=users[0], category=category, title="Apex Post")


def test_sync_self_shard_increments_likes_but_not_apex_shards(monkeypatch, users, post):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    author = users[0]

    res_on = toggle_soul_shard(author, post.public_id)
    assert res_on == {"sharded": True, "likes_count": 1}
    post.refresh_from_db()
    assert post.likes_count == 1
    assert post.apex_shards_count == 0

    res_off = toggle_soul_shard(author, post.public_id)
    assert res_off == {"sharded": False, "likes_count": 0}
    post.refresh_from_db()
    assert post.likes_count == 0
    assert post.apex_shards_count == 0


def test_sync_other_user_shard_and_unshard_updates_both_counters(monkeypatch, users, post):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    author, alice, bob = users

    toggle_soul_shard(author, post.public_id)
    res_alice = toggle_soul_shard(alice, post.public_id)
    assert res_alice == {"sharded": True, "likes_count": 2}
    res_bob = toggle_soul_shard(bob, post.public_id)
    assert res_bob == {"sharded": True, "likes_count": 3}

    post.refresh_from_db()
    assert post.likes_count == 3
    assert post.apex_shards_count == 2

    res_unshard = toggle_soul_shard(alice, post.public_id)
    assert res_unshard == {"sharded": False, "likes_count": 2}
    post.refresh_from_db()
    assert post.likes_count == 2
    assert post.apex_shards_count == 1


def test_sync_unshard_never_decrements_apex_shards_below_zero(monkeypatch, users, post):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    alice = users[1]

    # Simulate an existing SoulShard row while apex_shards_count is already 0.
    SoulShard.objects.create(post=post, user=alice)
    Post.objects.filter(pk=post.pk).update(likes_count=1, apex_shards_count=0)

    res = toggle_soul_shard(alice, post.public_id)
    assert res == {"sharded": False, "likes_count": 0}
    post.refresh_from_db()
    assert post.likes_count == 0
    assert post.apex_shards_count == 0


def test_flush_task_sets_apex_shards_count_excluding_author(monkeypatch, users, post):
    fake = FakeValkey()
    monkeypatch.setattr(shard_store, "get_client", lambda: fake)
    author, alice, bob = users

    toggle_soul_shard(author, post.public_id)
    toggle_soul_shard(alice, post.public_id)
    toggle_soul_shard(bob, post.public_id)

    assert flush_soul_shards_task() == 1
    post.refresh_from_db()
    assert post.likes_count == 3
    assert post.apex_shards_count == 2

    # Unshard both non-authors; only author remains.
    toggle_soul_shard(alice, post.public_id)
    toggle_soul_shard(bob, post.public_id)
    assert flush_soul_shards_task() == 1
    post.refresh_from_db()
    assert post.likes_count == 1
    assert post.apex_shards_count == 0


def test_flush_task_skips_deleted_post_and_clears_key(monkeypatch, users, post):
    fake = FakeValkey()
    monkeypatch.setattr(shard_store, "get_client", lambda: fake)

    toggle_soul_shard(users[1], post.public_id)
    post_id = post.id
    post.delete()

    assert flush_soul_shards_task() == 1
    assert not fake.exists(shard_store.post_key(post_id))


def test_backfill_migration_counts_only_non_self_shards(users, post):
    author, alice, bob = users
    other_post = Post.objects.create(
        author=alice,
        category=post.category,
        title="Self-only Post",
        apex_shards_count=5,  # stale value should be reset to 0
    )

    SoulShard.objects.create(post=post, user=author)
    SoulShard.objects.create(post=post, user=alice)
    SoulShard.objects.create(post=post, user=bob)
    SoulShard.objects.create(post=other_post, user=alice)
    Post.objects.filter(pk=post.pk).update(apex_shards_count=0)

    migration_mod = importlib.import_module("apps.posts.migrations.0007_post_apex_shards_count")
    migration_mod.backfill_apex_shards_count(apps, None)

    post.refresh_from_db()
    other_post.refresh_from_db()
    assert post.apex_shards_count == 2
    assert other_post.apex_shards_count == 0


def test_post_admin_exposes_apex_shards_count():
    assert "apex_shards_count" in PostAdmin.list_display
    assert "apex_shards_count" in PostAdmin.readonly_fields
