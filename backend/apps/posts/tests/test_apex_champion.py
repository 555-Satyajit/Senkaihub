"""Tests for Apex Champion summaries on posts, gallery, and user profiles."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.posts.apex_selectors import (
    champion_summaries_for_posts,
    champion_summaries_for_users,
)
from apps.posts.models import HallOfFameEntry, Post, PostCategory
from apps.users.tests.factories import UserFactory

User = get_user_model()

FEED_URL = "/api/posts/"
GALLERY_URL = "/api/posts/apex/gallery"
IMAGE_URL = "https://media.example.com/posts/1/art.webp"


@pytest.fixture(autouse=True)
def _apex_default_settings(settings):
    """Pin default Apex settings so local .env overrides cannot break tests."""
    settings.APEX_BOOST_SLOT_INDEX = 3
    settings.APEX_BOOST_POOL_SIZE = 20
    settings.APEX_GALLERY_PAGE_CACHE_TTL = 60
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 7
    settings.APEX_MIN_SHARDS_EARNED = 10
    settings.APEX_TRENDING_WINDOW_DAYS = 14


def _make_user(username: str, *, is_private: bool = False):
    return UserFactory(
        username=username,
        email=f"{username}@example.com",
        is_private=is_private,
    )


def _make_category(slug: str = "fan-art", *, is_gallery_eligible: bool = True) -> PostCategory:
    return PostCategory.objects.create(
        name=slug.replace("-", " ").title(),
        slug=slug,
        is_active=True,
        is_gallery_eligible=is_gallery_eligible,
    )


def _make_post(
    author,
    category: PostCategory,
    *,
    title: str = "Artwork",
    include_in_gallery: bool = True,
) -> Post:
    return Post.objects.create(
        author=author,
        title=title,
        caption="caption",
        category=category,
        image_url=IMAGE_URL,
        include_in_gallery=include_in_gallery,
        apex_status=Post.ApexStatus.ELIGIBLE,
    )


def _make_hof_entry(
    *,
    post: Post | None,
    author,
    period_type: str = HallOfFameEntry.PERIOD_WEEKLY,
    period_key: str = "2026-W50",
    scope: str = "all",
    rank: int = 1,
    awarded_at=None,
) -> HallOfFameEntry:
    entry = HallOfFameEntry.objects.create(
        period_type=period_type,
        period_key=period_key,
        scope=scope,
        rank=rank,
        post=post,
        author=author,
        score=100.0,
        shards=10,
        comments=2,
    )
    if awarded_at is not None:
        HallOfFameEntry.objects.filter(pk=entry.pk).update(awarded_at=awarded_at)
        entry.refresh_from_db()
    return entry


@pytest.mark.django_db
class TestChampionSelectors:
    def test_empty_input_runs_zero_queries(self):
        with CaptureQueriesContext(connection) as ctx:
            assert champion_summaries_for_posts([]) == {}
            assert champion_summaries_for_users([]) == {}
        assert len(ctx) == 0

    def test_post_summary_reduces_count_best_rank_and_latest_period(self):
        author = _make_user("champion")
        cat = _make_category()
        post = _make_post(author, cat)
        earlier = timezone.now() - timedelta(days=7)
        later = timezone.now() - timedelta(days=1)

        _make_hof_entry(
            post=post,
            author=author,
            period_type=HallOfFameEntry.PERIOD_WEEKLY,
            period_key="2026-W49",
            rank=3,
            awarded_at=earlier,
        )
        _make_hof_entry(
            post=post,
            author=author,
            period_type=HallOfFameEntry.PERIOD_MONTHLY,
            period_key="2026-12",
            rank=1,
            awarded_at=later,
        )

        summaries = champion_summaries_for_posts([post.id])
        assert summaries == {
            post.id: {
                "count": 2,
                "best_rank": 1,
                "latest_period_type": "monthly",
                "latest_period_key": "2026-12",
            }
        }

    def test_deleted_post_entry_still_counts_for_user(self):
        author = _make_user("veteran")
        cat = _make_category()
        post = _make_post(author, cat)
        _make_hof_entry(
            post=post,
            author=author,
            period_type=HallOfFameEntry.PERIOD_YEARLY,
            period_key="2026",
            rank=2,
        )
        post_id = post.id
        post.delete()

        assert champion_summaries_for_posts([post_id]) == {}
        assert champion_summaries_for_users([author.id]) == {
            author.id: {
                "count": 1,
                "best_rank": 2,
                "latest_period_type": "yearly",
                "latest_period_key": "2026",
            }
        }


@pytest.mark.django_db
class TestFeedPostDetailAndGalleryChampion:
    def test_feed_and_post_detail_return_champion_and_null(self, fake_valkey):
        author = _make_user("artist")
        cat = _make_category()
        winner = _make_post(author, cat, title="Winner")
        regular = _make_post(author, cat, title="Regular")
        earlier = timezone.now() - timedelta(days=10)
        later = timezone.now() - timedelta(days=1)

        _make_hof_entry(
            post=winner,
            author=author,
            period_type=HallOfFameEntry.PERIOD_WEEKLY,
            period_key="2026-W48",
            rank=3,
            awarded_at=earlier,
        )
        _make_hof_entry(
            post=winner,
            author=author,
            period_type=HallOfFameEntry.PERIOD_WEEKLY,
            period_key="2026-W50",
            rank=1,
            awarded_at=later,
        )

        client = Client()
        feed_res = client.get(FEED_URL)
        assert feed_res.status_code == 200
        by_id = {item["public_id"]: item for item in feed_res.json()["items"]}

        expected = {
            "count": 2,
            "best_rank": 1,
            "latest_period_type": "weekly",
            "latest_period_key": "2026-W50",
        }
        assert by_id[str(winner.public_id)]["apex_champion"] == expected
        assert by_id[str(regular.public_id)]["apex_champion"] is None

        detail_winner = client.get(f"/api/posts/{winner.public_id}")
        assert detail_winner.status_code == 200
        assert detail_winner.json()["apex_champion"] == expected

        detail_regular = client.get(f"/api/posts/{regular.public_id}")
        assert detail_regular.status_code == 200
        assert detail_regular.json()["apex_champion"] is None

    def test_gallery_returns_apex_champion(self, fake_valkey):
        author = _make_user("galleryartist")
        User.objects.filter(pk=author.pk).update(
            date_joined=timezone.now() - timedelta(days=30),
            shards_earned=50,
        )
        cat = _make_category()
        winner = _make_post(author, cat, title="Gallery Winner", include_in_gallery=True)
        regular = _make_post(author, cat, title="Gallery Regular", include_in_gallery=True)
        _make_hof_entry(
            post=winner,
            author=author,
            period_type=HallOfFameEntry.PERIOD_WEEKLY,
            period_key="2026-W50",
            rank=2,
        )

        client = Client()
        res = client.get(GALLERY_URL)
        assert res.status_code == 200
        by_id = {item["public_id"]: item for item in res.json()["items"]}
        assert by_id[str(winner.public_id)]["apex_champion"] == {
            "count": 1,
            "best_rank": 2,
            "latest_period_type": "weekly",
            "latest_period_key": "2026-W50",
        }
        assert by_id[str(regular.public_id)]["apex_champion"] is None

    def test_feed_adds_exactly_one_champion_query_regardless_of_page_size(self, fake_valkey):
        author = _make_user("prolific")
        cat = _make_category()
        posts = [_make_post(author, cat, title=f"Art {i}") for i in range(6)]
        for idx, post in enumerate(posts, start=1):
            _make_hof_entry(
                post=post,
                author=author,
                period_type=HallOfFameEntry.PERIOD_WEEKLY,
                period_key=f"2026-W{40 + idx:02d}",
                rank=idx,
            )

        client = Client()
        with CaptureQueriesContext(connection) as small_ctx:
            res_small = client.get(f"{FEED_URL}?limit=2")
        assert res_small.status_code == 200

        with CaptureQueriesContext(connection) as large_ctx:
            res_large = client.get(f"{FEED_URL}?limit=6")
        assert res_large.status_code == 200

        small_hof_queries = [q for q in small_ctx if "halloffameentry" in q["sql"].lower()]
        large_hof_queries = [q for q in large_ctx if "halloffameentry" in q["sql"].lower()]
        assert len(small_hof_queries) == 1
        assert len(large_hof_queries) == 1
        assert len(small_ctx) == len(large_ctx)


@pytest.mark.django_db
class TestProfileApexChampion:
    def test_profile_aggregates_across_posts_including_deleted_post(self):
        author = _make_user("hofuser")
        cat = _make_category()
        live_post = _make_post(author, cat, title="Live")
        deleted_post = _make_post(author, cat, title="Deleted")
        earlier = timezone.now() - timedelta(days=5)
        later = timezone.now() - timedelta(days=1)

        _make_hof_entry(
            post=deleted_post,
            author=author,
            period_type=HallOfFameEntry.PERIOD_WEEKLY,
            period_key="2026-W49",
            rank=1,
            awarded_at=earlier,
        )
        _make_hof_entry(
            post=live_post,
            author=author,
            period_type=HallOfFameEntry.PERIOD_MONTHLY,
            period_key="2026-12",
            rank=4,
            awarded_at=later,
        )
        deleted_post.delete()

        client = Client()
        res = client.get(f"/api/users/{author.username}/profile")
        assert res.status_code == 200
        assert res.json()["apex_champion"] == {
            "count": 2,
            "best_rank": 1,
            "latest_period_type": "monthly",
            "latest_period_key": "2026-12",
        }

    def test_non_champion_profile_returns_null(self):
        author = _make_user("normaluser")
        client = Client()
        res = client.get(f"/api/users/{author.username}/profile")
        assert res.status_code == 200
        assert res.json()["apex_champion"] is None

    def test_private_profile_shows_own_champion_badge(self):
        author = _make_user("privatechamp", is_private=True)
        cat = _make_category()
        post = _make_post(author, cat)
        _make_hof_entry(
            post=post,
            author=author,
            period_type=HallOfFameEntry.PERIOD_WEEKLY,
            period_key="2026-W50",
            rank=1,
        )

        client = Client()
        client.force_login(author)
        res = client.get(f"/api/users/{author.username}/profile")
        assert res.status_code == 200
        assert res.json()["apex_champion"] == {
            "count": 1,
            "best_rank": 1,
            "latest_period_type": "weekly",
            "latest_period_key": "2026-W50",
        }

    def test_profile_falls_back_gracefully_when_cache_raises(self):
        author = _make_user("cachefail")
        cat = _make_category()
        post = _make_post(author, cat)
        _make_hof_entry(
            post=post,
            author=author,
            period_type=HallOfFameEntry.PERIOD_WEEKLY,
            period_key="2026-W50",
            rank=2,
        )

        client = Client()
        with (
            patch("apps.users.selectors.cache.get", side_effect=RuntimeError("valkey down")),
            patch("apps.users.selectors.cache.set", side_effect=RuntimeError("valkey down")),
        ):
            res = client.get(f"/api/users/{author.username}/profile")
        assert res.status_code == 200
        assert res.json()["apex_champion"] == {
            "count": 1,
            "best_rank": 2,
            "latest_period_type": "weekly",
            "latest_period_key": "2026-W50",
        }
