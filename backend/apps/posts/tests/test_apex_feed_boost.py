"""Tests for feed `is_apex_gallery` flag and Apex discovery boost slot."""

from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.clans.models import Clan
from apps.clans.tests.factories import make_clan
from apps.posts import shard_store
from apps.posts.apex_keys import gallery_zset_key
from apps.posts.models import Post, PostCategory, SoulShard

User = get_user_model()

FEED_URL = "/api/posts/"
IMAGE_URL = "https://media.example.com/posts/1/art.webp"


@pytest.fixture(autouse=True)
def _apex_default_settings(settings):
    """Pin default Apex settings so local .env overrides cannot break tests."""
    settings.APEX_BOOST_SLOT_INDEX = 3
    settings.APEX_BOOST_POOL_SIZE = 20
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 7
    settings.APEX_MIN_SHARDS_EARNED = 10
    settings.APEX_TRENDING_WINDOW_DAYS = 14


def _make_user(username: str, *, is_private: bool = False):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="pw",
        is_private=is_private,
    )


def _make_post(
    author,
    category: PostCategory,
    *,
    title: str = "Post",
    image_url: str = IMAGE_URL,
    include_in_gallery: bool = False,
    clan: Clan | None = None,
    apex_status: str = Post.ApexStatus.ELIGIBLE,
    created_at=None,
) -> Post:
    post = Post.objects.create(
        author=author,
        title=title,
        caption="caption",
        category=category,
        clan=clan,
        image_url=image_url,
        include_in_gallery=include_in_gallery,
        apex_status=apex_status,
    )
    if created_at is not None:
        Post.objects.filter(pk=post.pk).update(created_at=created_at)
        post.refresh_from_db()
    return post


@pytest.mark.django_db
class TestIsApexGalleryFlag:
    def test_flag_true_only_for_opted_in_post_in_eligible_category(self):
        author = _make_user("artist")
        eligible_cat = PostCategory.objects.create(
            name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
        )
        other_cat = PostCategory.objects.create(
            name="Discussion", slug="discussion", is_active=True, is_gallery_eligible=False
        )

        in_gallery = _make_post(author, eligible_cat, title="Gallery Art", include_in_gallery=True)
        opted_out = _make_post(author, eligible_cat, title="Not Gallery", include_in_gallery=False)
        wrong_cat = _make_post(author, other_cat, title="Discussion", include_in_gallery=True)

        client = Client()
        res = client.get(FEED_URL)
        assert res.status_code == 200
        by_id = {item["public_id"]: item for item in res.json()["items"]}

        assert by_id[str(in_gallery.public_id)]["is_apex_gallery"] is True
        assert by_id[str(in_gallery.public_id)]["is_boosted"] is False
        assert by_id[str(opted_out.public_id)]["is_apex_gallery"] is False
        assert by_id[str(wrong_cat.public_id)]["is_apex_gallery"] is False

        # Detail endpoint inherits both fields; is_boosted is always False.
        detail_res = client.get(f"{FEED_URL}{in_gallery.public_id}")
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["is_apex_gallery"] is True
        assert detail["is_boosted"] is False


@pytest.mark.django_db
class TestDiscoveryBoostSlot:
    def _seed_organic_and_trending(self, fake_valkey, *, organic_count: int = 5):
        now = timezone.now()
        artist = _make_user("artist")
        viewer = _make_user("viewer")
        cat = PostCategory.objects.create(
            name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
        )
        # Older gallery post that sits beyond page 1 organically.
        boosted = _make_post(
            artist,
            cat,
            title="Trending Art",
            include_in_gallery=True,
            created_at=now - timedelta(days=5),
        )
        clan = make_clan(slug="crimson")
        organic = [
            _make_post(
                artist,
                cat,
                title=f"Organic {i}",
                clan=clan,
                created_at=now - timedelta(minutes=i),
            )
            for i in range(organic_count)
        ]
        fake_valkey.zadd(gallery_zset_key("all", "trending"), {str(boosted.id): 99.0})
        return artist, viewer, cat, boosted, organic

    def test_inserts_boosted_post_at_slot_index_3(self, fake_valkey):
        _, viewer, _, boosted, _ = self._seed_organic_and_trending(fake_valkey, organic_count=5)
        client = Client()
        client.force_login(viewer)

        res = client.get(f"{FEED_URL}?limit=5")
        assert res.status_code == 200
        items = res.json()["items"]

        boosted_items = [item for item in items if item["is_boosted"]]
        assert len(boosted_items) == 1
        assert items[3]["public_id"] == str(boosted.public_id)
        assert items[3]["is_boosted"] is True
        assert items[3]["is_apex_gallery"] is True

    def test_appends_boosted_post_when_fewer_than_4_organic_items(self, fake_valkey):
        _, viewer, _, boosted, _ = self._seed_organic_and_trending(fake_valkey, organic_count=2)
        client = Client()
        client.force_login(viewer)

        res = client.get(f"{FEED_URL}?limit=2")
        assert res.status_code == 200
        items = res.json()["items"]

        assert len(items) == 3
        assert items[2]["public_id"] == str(boosted.public_id)
        assert items[2]["is_boosted"] is True

    def test_no_boost_with_cursor_or_filters_or_no_valkey(self, fake_valkey, monkeypatch):
        artist, viewer, cat, boosted, _ = self._seed_organic_and_trending(
            fake_valkey, organic_count=6
        )
        client = Client()
        client.force_login(viewer)

        # Page 1 has boost + next_cursor.
        page1 = client.get(f"{FEED_URL}?limit=4").json()
        assert any(i["is_boosted"] for i in page1["items"])
        assert page1["next_cursor"] is not None

        # Page 2 (cursor present) has no boost.
        page2 = client.get(f"{FEED_URL}?limit=4&cursor={page1['next_cursor']}").json()
        assert not any(i["is_boosted"] for i in page2["items"])

        # Any filter disables boost.
        for qs in (
            f"category_slug={cat.slug}",
            "clan=crimson",
            f"author_username={artist.username}",
        ):
            filtered = client.get(f"{FEED_URL}?{qs}").json()
            assert not any(i["is_boosted"] for i in filtered["items"]), qs

        # LocMemCache / no Valkey client disables boost.
        monkeypatch.setattr(shard_store, "get_client", lambda: None)
        no_valkey = client.get(f"{FEED_URL}?limit=4").json()
        assert not any(i["is_boosted"] for i in no_valkey["items"])

        # Sanity check: boosted post was still valid in DB.
        assert boosted.pk is not None

    def test_valkey_outage_does_not_break_feed(self, monkeypatch):
        artist = _make_user("artist")
        cat = PostCategory.objects.create(
            name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
        )
        _make_post(artist, cat, title="Organic 1")

        broken = MagicMock()
        broken.zrevrange.side_effect = ConnectionError("valkey down")
        broken.pipeline.side_effect = ConnectionError("valkey down")
        monkeypatch.setattr(shard_store, "get_client", lambda: broken)

        res = Client().get(FEED_URL)
        assert res.status_code == 200
        items = res.json()["items"]
        assert len(items) == 1
        assert items[0]["is_boosted"] is False

    def test_live_shard_lookup_failure_skips_boost(self, fake_valkey, monkeypatch):
        _, viewer, _, _, _ = self._seed_organic_and_trending(fake_valkey, organic_count=4)
        monkeypatch.setattr(
            shard_store,
            "live_state",
            MagicMock(side_effect=ConnectionError("valkey pipeline down")),
        )

        client = Client()
        client.force_login(viewer)
        res = client.get(f"{FEED_URL}?limit=4")
        assert res.status_code == 200
        items = res.json()["items"]
        assert len(items) == 4
        assert not any(i["is_boosted"] for i in items)

    def test_excludes_own_sharded_on_page_private_and_held_posts(self, fake_valkey):
        now = timezone.now()
        viewer = _make_user("viewer")
        artist = _make_user("artist")
        private_author = _make_user("secret", is_private=True)
        cat = PostCategory.objects.create(
            name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
        )

        # Organic page posts (newest 4).
        on_page = _make_post(
            artist,
            cat,
            title="On Page",
            include_in_gallery=True,
            created_at=now - timedelta(minutes=1),
        )
        for i in range(2, 5):
            _make_post(artist, cat, title=f"Organic {i}", created_at=now - timedelta(minutes=i))

        # Candidates in trending ZSET (older than page 1):
        own_post = _make_post(
            viewer, cat, title="Own", include_in_gallery=True, created_at=now - timedelta(days=2)
        )
        sharded_db = _make_post(
            artist,
            cat,
            title="Sharded DB",
            include_in_gallery=True,
            created_at=now - timedelta(days=3),
        )
        SoulShard.objects.create(user=viewer, post=sharded_db)

        sharded_live = _make_post(
            artist,
            cat,
            title="Sharded Live",
            include_in_gallery=True,
            created_at=now - timedelta(days=4),
        )
        fake_valkey.sadd(shard_store.post_key(sharded_live.id), str(viewer.id))

        private_post = _make_post(
            private_author,
            cat,
            title="Private",
            include_in_gallery=True,
            created_at=now - timedelta(days=5),
        )
        held_post = _make_post(
            artist,
            cat,
            title="Held",
            include_in_gallery=True,
            apex_status=Post.ApexStatus.HELD,
            created_at=now - timedelta(days=6),
        )
        winner = _make_post(
            artist,
            cat,
            title="Winner",
            include_in_gallery=True,
            created_at=now - timedelta(days=7),
        )

        fake_valkey.zadd(
            gallery_zset_key("all", "trending"),
            {
                str(on_page.id): 100.0,
                str(own_post.id): 90.0,
                str(sharded_db.id): 80.0,
                str(sharded_live.id): 70.0,
                str(private_post.id): 60.0,
                str(held_post.id): 50.0,
                str(winner.id): 40.0,
            },
        )

        client = Client()
        client.force_login(viewer)
        res = client.get(f"{FEED_URL}?limit=4")
        assert res.status_code == 200
        items = res.json()["items"]

        boosted = [i for i in items if i["is_boosted"]]
        assert len(boosted) == 1
        assert boosted[0]["public_id"] == str(winner.public_id)
        assert items[3]["public_id"] == str(winner.public_id)

    def test_anonymous_viewer_gets_public_boost_and_skips_private(self, fake_valkey):
        now = timezone.now()
        artist = _make_user("artist")
        private_author = _make_user("secret", is_private=True)
        cat = PostCategory.objects.create(
            name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
        )
        for i in range(4):
            _make_post(artist, cat, title=f"Organic {i}", created_at=now - timedelta(minutes=i))

        private_post = _make_post(
            private_author,
            cat,
            title="Private",
            include_in_gallery=True,
            created_at=now - timedelta(days=2),
        )
        public_winner = _make_post(
            artist,
            cat,
            title="Public Winner",
            include_in_gallery=True,
            created_at=now - timedelta(days=3),
        )
        fake_valkey.zadd(
            gallery_zset_key("all", "trending"),
            {str(private_post.id): 100.0, str(public_winner.id): 50.0},
        )

        res = Client().get(f"{FEED_URL}?limit=4")
        assert res.status_code == 200
        items = res.json()["items"]
        assert items[3]["public_id"] == str(public_winner.public_id)
        assert items[3]["is_boosted"] is True

    def test_next_cursor_is_identical_with_and_without_boost(self, fake_valkey):
        _, viewer, _, boosted, _ = self._seed_organic_and_trending(fake_valkey, organic_count=6)
        client = Client()
        client.force_login(viewer)

        with_boost = client.get(f"{FEED_URL}?limit=4").json()
        assert any(i["is_boosted"] for i in with_boost["items"])

        fake_valkey.delete(gallery_zset_key("all", "trending"))
        without_boost = client.get(f"{FEED_URL}?limit=4").json()
        assert not any(i["is_boosted"] for i in without_boost["items"])

        assert with_boost["next_cursor"] == without_boost["next_cursor"]
        assert boosted.pk is not None

    def test_boost_uses_at_most_two_extra_queries(self, fake_valkey):
        _, viewer, _, _, _ = self._seed_organic_and_trending(fake_valkey, organic_count=5)
        client = Client()
        client.force_login(viewer)

        with CaptureQueriesContext(connection) as boosted_queries:
            res_boosted = client.get(f"{FEED_URL}?limit=4")
        assert res_boosted.status_code == 200
        assert any(i["is_boosted"] for i in res_boosted.json()["items"])

        fake_valkey.delete(gallery_zset_key("all", "trending"))
        with CaptureQueriesContext(connection) as plain_queries:
            res_plain = client.get(f"{FEED_URL}?limit=4")
        assert res_plain.status_code == 200
        assert not any(i["is_boosted"] for i in res_plain.json()["items"])

        extra = len(boosted_queries) - len(plain_queries)
        assert extra <= 2
