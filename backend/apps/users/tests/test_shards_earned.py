"""Tests for User.shards_earned maintenance (non-self Soul Shards only)."""

import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.test import Client, override_settings

from apps.posts import shard_store
from apps.posts import tasks as post_tasks
from apps.posts.models import Post, PostCategory, PostComment
from apps.posts.services import (
    delete_post,
    moderator_soft_delete_comments,
    soft_delete_comment,
    toggle_comment_soul_shard,
    toggle_soul_shard,
)
from apps.posts.tasks import flush_comment_soul_shards_task, flush_soul_shards_task
from apps.posts.tests.fake_valkey import FakeValkey
from apps.users import selectors
from apps.users.services import recompute_shards_earned
from common.errors import RuleViolation

User = get_user_model()


@pytest.fixture
def users(db):
    return [
        User.objects.create_user(
            username=f"shard_u{i}",
            email=f"shard_u{i}@example.com",
            password="pw",
            trust_level=1,
        )
        for i in range(5)
    ]


@pytest.fixture
def category(db):
    return PostCategory.objects.create(name="Art", slug="art-shards-earned-test")


def test_self_shards_only_keep_shards_earned_at_zero(monkeypatch, users, category):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    author = users[0]
    post = Post.objects.create(author=author, category=category, title="Own Post")
    comment = PostComment.objects.create(post=post, author=author, content="Own comment")

    toggle_soul_shard(author, post.public_id)
    toggle_comment_soul_shard(author, comment.id)

    author.refresh_from_db()
    assert author.shards_earned == 0
    assert selectors._compute_shards_earned(author) == 0


def test_sync_path_counts_non_self_post_and_comment_shards_and_unshard(
    monkeypatch, users, category
):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    author, u1, u2, u3, u4 = users
    post = Post.objects.create(author=author, category=category, title="Sync Post")
    comment = PostComment.objects.create(post=post, author=author, content="Sync comment")

    # Self-shards should not count; 3 non-self post shards + 2 non-self comment shards = 5.
    toggle_soul_shard(author, post.public_id)
    for sharder in (u1, u2, u3):
        toggle_soul_shard(sharder, post.public_id)
    toggle_comment_soul_shard(author, comment.id)
    for sharder in (u1, u4):
        toggle_comment_soul_shard(sharder, comment.id)

    author.refresh_from_db()
    assert author.shards_earned == 5

    # Un-sharding lowers the count.
    toggle_soul_shard(u1, post.public_id)
    toggle_comment_soul_shard(u4, comment.id)
    author.refresh_from_db()
    assert author.shards_earned == 3


def test_flush_tasks_update_shards_earned_for_posts_and_comments(monkeypatch, users, category):
    fake = FakeValkey()
    monkeypatch.setattr(shard_store, "get_client", lambda: fake)
    author, u1, u2, u3, u4 = users
    post = Post.objects.create(author=author, category=category, title="Flush Post")
    comment = PostComment.objects.create(post=post, author=author, content="Flush comment")

    toggle_soul_shard(author, post.public_id)
    for sharder in (u1, u2, u3):
        toggle_soul_shard(sharder, post.public_id)
    toggle_comment_soul_shard(author, comment.id)
    for sharder in (u1, u4):
        toggle_comment_soul_shard(sharder, comment.id)

    assert flush_soul_shards_task() == 1
    assert flush_comment_soul_shards_task() == 1

    author.refresh_from_db()
    assert author.shards_earned == 5

    # Un-sharding via flush lowers shards_earned.
    toggle_soul_shard(u2, post.public_id)
    toggle_comment_soul_shard(u1, comment.id)
    assert flush_soul_shards_task() == 1
    assert flush_comment_soul_shards_task() == 1

    author.refresh_from_db()
    assert author.shards_earned == 3


def test_delete_post_and_soft_delete_comment_lower_shards_earned(monkeypatch, users, category):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    author, u1, u2, u3, _ = users
    post1 = Post.objects.create(author=author, category=category, title="Post 1")
    post2 = Post.objects.create(author=author, category=category, title="Post 2")
    comment = PostComment.objects.create(post=post2, author=author, content="Nice")
    mod_comment = PostComment.objects.create(post=post2, author=u3, content="Other user")

    toggle_soul_shard(u1, post1.public_id)
    toggle_soul_shard(u2, post1.public_id)
    toggle_soul_shard(u1, post2.public_id)
    toggle_comment_soul_shard(u2, comment.id)
    toggle_comment_soul_shard(u1, mod_comment.id)

    author.refresh_from_db()
    u3.refresh_from_db()
    assert author.shards_earned == 4
    assert u3.shards_earned == 1

    # Deleting post1 lowers author's shards_earned by post1's apex_shards_count (2).
    delete_post(author, post1.public_id)
    author.refresh_from_db()
    assert author.shards_earned == 2

    # Soft-deleting comment lowers author's shards_earned by 1.
    soft_delete_comment(author, comment.id)
    author.refresh_from_db()
    assert author.shards_earned == 1

    # Moderator soft-deleting comment lowers u3's shards_earned to 0.
    assert moderator_soft_delete_comments([mod_comment.id]) == 1
    u3.refresh_from_db()
    assert u3.shards_earned == 0


def test_profile_endpoint_returns_maintained_value_and_invalidates_cache(
    monkeypatch, users, category, django_capture_on_commit_callbacks
):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    cache.clear()
    author, u1, u2, _, _ = users
    post = Post.objects.create(author=author, category=category, title="Profile Post")

    client = Client()
    res = client.get(f"/api/users/{author.username}/profile")
    assert res.status_code == 200
    assert res.json()["shards_earned"] == 0

    with django_capture_on_commit_callbacks(execute=True):
        toggle_soul_shard(author, post.public_id)
        toggle_soul_shard(u1, post.public_id)
        toggle_soul_shard(u2, post.public_id)

    res_after = client.get(f"/api/users/{author.username}/profile")
    assert res_after.status_code == 200
    assert res_after.json()["shards_earned"] == 2


def test_recompute_shards_earned_for_unknown_user_returns_zero(db):
    assert recompute_shards_earned(999_999_999) == 0


def test_delete_post_rejects_non_owner_and_unknown_without_changing_totals(
    monkeypatch, users, category
):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    author, other, commenter, _, _ = users
    post = Post.objects.create(author=author, category=category, title="Owned Post")
    comment = PostComment.objects.create(post=post, author=commenter, content="Great post")
    toggle_soul_shard(other, post.public_id)
    toggle_comment_soul_shard(author, comment.id)

    author.refresh_from_db()
    commenter.refresh_from_db()
    assert author.shards_earned == 1
    assert commenter.shards_earned == 1

    with pytest.raises(RuleViolation) as exc_non_owner:
        delete_post(other, post.public_id)
    assert exc_non_owner.value.status == 404

    with pytest.raises(RuleViolation) as exc_unknown:
        delete_post(author, uuid.uuid4())
    assert exc_unknown.value.status == 404

    assert Post.objects.filter(pk=post.pk).exists()
    assert PostComment.objects.filter(pk=comment.pk, is_deleted=False).exists()
    author.refresh_from_db()
    commenter.refresh_from_db()
    assert author.shards_earned == 1
    assert commenter.shards_earned == 1


def test_flush_requeues_post_ids_when_author_recompute_fails(monkeypatch, users, category):
    fake = FakeValkey()
    monkeypatch.setattr(shard_store, "get_client", lambda: fake)
    author1, author2, sharder, _, _ = users
    post1 = Post.objects.create(author=author1, category=category, title="Fail Author Post")
    post2 = Post.objects.create(author=author2, category=category, title="Ok Author Post")

    toggle_soul_shard(sharder, post1.public_id)
    toggle_soul_shard(sharder, post2.public_id)

    real_recompute = recompute_shards_earned

    def flaky_recompute(uid: int) -> int:
        if uid == author1.id:
            raise RuntimeError("transient db error")
        return real_recompute(uid)

    monkeypatch.setattr(post_tasks, "recompute_shards_earned", flaky_recompute)
    assert flush_soul_shards_task() == 2

    # author2 succeeded while author1's post was re-queued for retry.
    author2.refresh_from_db()
    assert author2.shards_earned == 1
    queued = shard_store.members(fake, shard_store.DIRTY_POSTS)
    assert post1.id in queued
    assert post2.id not in queued


def test_cache_invalidation_error_after_commit_is_swallowed(
    monkeypatch, users, category, django_capture_on_commit_callbacks
):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    author, sharder, _, _, _ = users
    post = Post.objects.create(author=author, category=category, title="Cache Fail Post")

    def boom(_key: str) -> None:
        raise RuntimeError("valkey down")

    monkeypatch.setattr(cache, "delete", boom)
    with django_capture_on_commit_callbacks(execute=True):
        toggle_soul_shard(sharder, post.public_id)

    author.refresh_from_db()
    assert author.shards_earned == 1


@pytest.mark.django_db(transaction=True)
def test_backfill_migration_matches_recompute_shards_earned():
    with override_settings(MIGRATION_MODULES={}):
        loader = MigrationLoader(connection)
        targets = [node for node in loader.graph.leaf_nodes() if node[0] != "users"] + [
            ("users", "0005_follow_model")
        ]
        from_state = loader.project_state(targets)
        migration = loader.get_migration("users", "0006_backfill_shards_earned")

        HistUser = from_state.apps.get_model("users", "User")
        HistCategory = from_state.apps.get_model("posts", "PostCategory")
        HistPost = from_state.apps.get_model("posts", "Post")
        HistComment = from_state.apps.get_model("posts", "PostComment")
        HistCommentShard = from_state.apps.get_model("posts", "CommentSoulShard")

        author = HistUser.objects.create(
            username="mig_se_author", email="mig_se_a@example.com", shards_earned=99
        )
        alice = HistUser.objects.create(
            username="mig_se_alice", email="mig_se_b@example.com", shards_earned=50
        )
        bob = HistUser.objects.create(username="mig_se_bob", email="mig_se_c@example.com")
        category = HistCategory.objects.create(name="Mig SE", slug="mig-se")

        post = HistPost.objects.create(
            author=author, category=category, title="P1", likes_count=4, apex_shards_count=3
        )
        # Alice has a post with only self-shards (apex_shards_count=0) and stale shards_earned=50.
        HistPost.objects.create(
            author=alice, category=category, title="P2", likes_count=1, apex_shards_count=0
        )
        active_comment = HistComment.objects.create(post=post, author=author, content="Active")
        deleted_comment = HistComment.objects.create(
            post=post, author=author, content="", is_deleted=True
        )

        # Self comment shard (ignored), 2 non-self active comment shards (counted),
        # 1 non-self shard on deleted comment (ignored).
        HistCommentShard.objects.create(comment=active_comment, user=author)
        HistCommentShard.objects.create(comment=active_comment, user=alice)
        HistCommentShard.objects.create(comment=active_comment, user=bob)
        HistCommentShard.objects.create(comment=deleted_comment, user=alice)

        with connection.schema_editor() as schema_editor:
            to_state = migration.apply(from_state.clone(), schema_editor)

        NewUser = to_state.apps.get_model("users", "User")
        assert NewUser.objects.get(pk=author.pk).shards_earned == 5
        assert NewUser.objects.get(pk=alice.pk).shards_earned == 0
        assert NewUser.objects.get(pk=bob.pk).shards_earned == 0

        # Verify exact parity with recompute_shards_earned.
        assert recompute_shards_earned(author.pk) == 5
        assert recompute_shards_earned(alice.pk) == 0
        assert recompute_shards_earned(bob.pk) == 0
