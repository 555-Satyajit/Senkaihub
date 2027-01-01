"""Tests for Post.apex_shards_count and the trust gate behind it (SoulShard.counts_for_apex)."""

import sys
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.test import override_settings
from django.test.utils import CaptureQueriesContext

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
            username=f"apex_u{i}",
            email=f"apex_u{i}@example.com",
            password="pw",
            trust_level=1,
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
    SoulShard.objects.create(post=post, user=alice, counts_for_apex=True)
    Post.objects.filter(pk=post.pk).update(likes_count=1, apex_shards_count=0)

    res = toggle_soul_shard(alice, post.public_id)
    assert res == {"sharded": False, "likes_count": 0}
    post.refresh_from_db()
    assert post.likes_count == 0
    assert post.apex_shards_count == 0


def test_sync_concurrent_unshard_does_not_double_decrement(monkeypatch, users, post):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    alice = users[1]

    SoulShard.objects.create(post=post, user=alice, counts_for_apex=True)
    Post.objects.filter(pk=post.pk).update(likes_count=2, apex_shards_count=2)

    # Simulate a concurrent request that already deleted the row before this delete() runs.
    monkeypatch.setattr(SoulShard, "delete", lambda self, *args, **kwargs: (0, {}))

    res = toggle_soul_shard(alice, post.public_id)
    assert res == {"sharded": False, "likes_count": 2}
    post.refresh_from_db()
    assert post.likes_count == 2
    assert post.apex_shards_count == 2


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


@pytest.mark.django_db(transaction=True)
def test_backfill_migration_counts_only_non_self_shards():
    with connection.cursor() as cursor:  # a column of that time, dropped by 0018
        cursor.execute("ALTER TABLE posts_post ADD COLUMN clan_name varchar(80) DEFAULT ''")
    with override_settings(MIGRATION_MODULES={}):
        loader = MigrationLoader(connection)
        targets = [node for node in loader.graph.leaf_nodes() if node[0] != "posts"] + [
            ("posts", "0007_post_apex_shards_count")
        ]
        from_state = loader.project_state(targets)
        migration = loader.get_migration("posts", "0008_backfill_apex_shards_count")

        HistUser = from_state.apps.get_model("users", "User")
        HistCategory = from_state.apps.get_model("posts", "PostCategory")
        HistPost = from_state.apps.get_model("posts", "Post")
        HistSoulShard = from_state.apps.get_model("posts", "SoulShard")

        author = HistUser.objects.create(username="mig_author", email="mig_a@example.com")
        alice = HistUser.objects.create(username="mig_alice", email="mig_b@example.com")
        bob = HistUser.objects.create(username="mig_bob", email="mig_c@example.com")
        category = HistCategory.objects.create(name="Mig Art", slug="mig-art")

        post = HistPost.objects.create(author=author, category=category, title="Backfill Post")
        self_only_post = HistPost.objects.create(
            author=alice, category=category, title="Self-only Post"
        )

        HistSoulShard.objects.create(post=post, user=author)
        HistSoulShard.objects.create(post=post, user=alice)
        HistSoulShard.objects.create(post=post, user=bob)
        HistSoulShard.objects.create(post=self_only_post, user=alice)

        with connection.schema_editor() as schema_editor:
            to_state = migration.apply(from_state.clone(), schema_editor)

        NewPost = to_state.apps.get_model("posts", "Post")
        assert NewPost.objects.get(pk=post.pk).apex_shards_count == 2
        assert NewPost.objects.get(pk=self_only_post.pk).apex_shards_count == 0


def test_post_admin_exposes_apex_shards_count():
    assert "apex_shards_count" in PostAdmin.list_display
    assert "apex_shards_count" in PostAdmin.readonly_fields


# --- Trust gate ---


@pytest.fixture(params=["sync", "flush"])
def shard(request, monkeypatch):
    """Toggle a shard and persist it, through the sync fallback and through Valkey."""
    fake = FakeValkey() if request.param == "flush" else None
    monkeypatch.setattr(shard_store, "get_client", lambda: fake)

    def shard(user, post):
        toggle_soul_shard(user, post.public_id)
        flush_soul_shards_task()
        post.refresh_from_db()
        return post.likes_count, post.apex_shards_count

    return shard


def _set_trust(user, level):
    user.trust_level = level
    user.save(update_fields=["trust_level"])


def test_new_accounts_raise_likes_but_not_apex_shards(shard, users, post):
    author, newcomer, trusted = users
    _set_trust(newcomer, 0)
    assert shard(newcomer, post) == (1, 0)
    assert shard(trusted, post) == (2, 1)
    # An author never counts, whatever their trust level.
    _set_trust(author, 3)
    assert shard(author, post) == (3, 1)

    author.refresh_from_db()
    assert author.shards_earned == 1


def test_the_answer_is_fixed_until_the_shard_is_given_again(shard, users, post):
    _, sharder, other = users
    _set_trust(sharder, 0)
    assert shard(sharder, post) == (1, 0)

    _set_trust(sharder, 1)
    assert shard(other, post) == (2, 1)  # a later flush doesn't re-judge the old row
    assert shard(sharder, post) == (1, 1)
    assert shard(sharder, post) == (2, 2)

    # Losing trust later doesn't take the shard back, and un-sharding removes what it added.
    _set_trust(sharder, 0)
    assert shard(other, post) == (1, 1)
    assert shard(sharder, post) == (0, 0)


def test_minimum_trust_level_is_a_setting(shard, users, post, settings):
    settings.APEX_MIN_SHARDER_TRUST_LEVEL = 2
    assert shard(users[1], post) == (1, 0)
    _set_trust(users[2], 2)
    assert shard(users[2], post) == (2, 1)


def test_flush_loads_trust_levels_in_one_query(monkeypatch, users, post):
    fake = FakeValkey()
    monkeypatch.setattr(shard_store, "get_client", lambda: fake)
    for user in users:
        toggle_soul_shard(user, post.public_id)
    with CaptureQueriesContext(connection) as queries:
        flush_soul_shards_task()
    assert sum('"trust_level"' in q["sql"] for q in queries) == 1


@pytest.mark.django_db(transaction=True)
def test_backfill_grandfathers_existing_non_self_shards():
    with override_settings(MIGRATION_MODULES={}):
        loader = MigrationLoader(connection)
        state = loader.project_state([("posts", "0013_soulshard_counts_for_apex")])
        migration = loader.get_migration("posts", "0014_backfill_counts_for_apex")
        migration_module = sys.modules[type(migration).__module__]

        author, alice, bob = (
            User.objects.create_user(username=name, email=f"{name}@example.com", trust_level=0)
            for name in ("bf_author", "bf_alice", "bf_bob")
        )
        category = PostCategory.objects.create(name="Backfill", slug="backfill")
        post = Post.objects.create(author=author, category=category, title="Old post")
        for user in (author, alice, bob):
            SoulShard.objects.create(post=post, user=user)

        with (
            patch.object(migration_module, "BATCH_SIZE", 1),
            connection.schema_editor() as schema_editor,
        ):
            migration.apply(state, schema_editor)

    counted = SoulShard.objects.filter(counts_for_apex=True).values_list("user_id", flat=True)
    assert set(counted) == {alice.id, bob.id}
