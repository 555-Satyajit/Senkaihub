"""Tests for Apex Category of the Week auto-pick, Beat schedule, admin cache clear, and API."""

from datetime import UTC, datetime, timedelta

import pytest
from celery.schedules import crontab
from django.conf import settings
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory
from django.utils import timezone

from apps.posts.admin import ApexSpotlightAdmin
from apps.posts.apex_selectors import get_current_spotlight
from apps.posts.apex_services import (
    APEX_SPOTLIGHT_CACHE_VER_KEY,
    invalidate_spotlight_cache,
    pick_apex_spotlight,
    rebuild_gallery_sets,
    spotlight_cache_key,
)
from apps.posts.models import ApexSpotlight, Post, PostCategory
from apps.posts.periods import period_key_for
from apps.posts.tasks import pick_apex_spotlight_task

User = get_user_model()

NOW = datetime(2026, 6, 15, 0, 5, tzinfo=UTC)  # Monday 00:05 UTC (2026-W25)
IMAGE_URL = "https://media.example.com/posts/1/art.webp"
GALLERY_URL = "/api/posts/apex/gallery"


@pytest.fixture(autouse=True)
def _apex_default_settings(settings):
    """Pin default Apex thresholds so local .env overrides cannot break baseline tests."""
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 7
    settings.APEX_MIN_SHARDS_EARNED = 10
    settings.APEX_TRENDING_WINDOW_DAYS = 14
    settings.APEX_GALLERY_PAGE_CACHE_TTL = 60


def _make_user(username: str, *, now: datetime = NOW):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="pw",
        date_joined=now - timedelta(days=30),
        shards_earned=25,
    )


def _make_post(
    author,
    category: PostCategory,
    *,
    created_at: datetime,
    include_in_gallery: bool = True,
    image_url: str = IMAGE_URL,
    apex_shards_count: int = 10,
) -> Post:
    post = Post.objects.create(
        author=author,
        category=category,
        title=f"{category.slug} post",
        image_url=image_url,
        include_in_gallery=include_in_gallery,
        apex_shards_count=apex_shards_count,
        likes_count=apex_shards_count,
    )
    Post.objects.filter(pk=post.pk).update(created_at=created_at)
    post.refresh_from_db()
    return post


@pytest.mark.django_db
def test_pick_apex_spotlight_selects_category_with_most_recent_gallery_posts():
    fan_art = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True, order=1
    )
    cosplay = PostCategory.objects.create(
        name="Cosplay", slug="cosplay", is_active=True, is_gallery_eligible=True, order=2
    )
    non_gallery = PostCategory.objects.create(
        name="Discussion", slug="discussion", is_active=True, is_gallery_eligible=False, order=0
    )
    inactive = PostCategory.objects.create(
        name="Archived", slug="archived", is_active=False, is_gallery_eligible=True, order=0
    )
    author = _make_user("spotlight_author")

    # Cosplay has 2 valid recent gallery posts -> should win.
    _make_post(author, cosplay, created_at=NOW - timedelta(days=1))
    _make_post(author, cosplay, created_at=NOW - timedelta(days=6, hours=23))

    # Fan Art has 1 valid post + several ineligible ones that must not count.
    _make_post(author, fan_art, created_at=NOW - timedelta(days=2))
    _make_post(author, fan_art, created_at=NOW - timedelta(days=7, seconds=1))  # too old
    _make_post(author, fan_art, created_at=NOW)  # at/after upper bound
    _make_post(author, fan_art, created_at=NOW - timedelta(days=1), include_in_gallery=False)
    _make_post(author, fan_art, created_at=NOW - timedelta(days=1), image_url="")

    # Non-gallery and inactive categories have 3 posts each but must be ignored.
    for _ in range(3):
        _make_post(author, non_gallery, created_at=NOW - timedelta(days=1))
        _make_post(author, inactive, created_at=NOW - timedelta(days=1))

    picked = pick_apex_spotlight(now=NOW)
    assert picked is not None
    assert picked.week_key == period_key_for("weekly", NOW)
    assert picked.category_id == cosplay.id
    assert picked.is_auto is True
    assert picked.headline == ""


@pytest.mark.django_db
def test_pick_apex_spotlight_tie_breaks_by_order_then_name():
    author = _make_user("tie_author")
    cat_b = PostCategory.objects.create(
        name="Beta Art", slug="beta-art", is_active=True, is_gallery_eligible=True, order=2
    )
    cat_a = PostCategory.objects.create(
        name="Alpha Art", slug="alpha-art", is_active=True, is_gallery_eligible=True, order=2
    )
    cat_first = PostCategory.objects.create(
        name="Zeta Art", slug="zeta-art", is_active=True, is_gallery_eligible=True, order=1
    )

    _make_post(author, cat_b, created_at=NOW - timedelta(days=1))
    _make_post(author, cat_a, created_at=NOW - timedelta(days=1))
    _make_post(author, cat_first, created_at=NOW - timedelta(days=1))

    # Lower `order` wins first.
    picked = pick_apex_spotlight(now=NOW)
    assert picked is not None
    assert picked.category_id == cat_first.id

    # Equal `order` -> alphabetical `name` wins.
    ApexSpotlight.objects.all().delete()
    PostCategory.objects.filter(pk=cat_first.pk).update(order=5)
    picked_name = pick_apex_spotlight(now=NOW)
    assert picked_name is not None
    assert picked_name.category_id == cat_a.id


@pytest.mark.django_db
def test_pick_apex_spotlight_preserves_existing_admin_row():
    author = _make_user("admin_keep_author")
    fan_art = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True, order=1
    )
    cosplay = PostCategory.objects.create(
        name="Cosplay", slug="cosplay", is_active=True, is_gallery_eligible=True, order=2
    )
    for _ in range(3):
        _make_post(author, cosplay, created_at=NOW - timedelta(days=1))

    week_key = period_key_for("weekly", NOW)
    manual = ApexSpotlight.objects.create(
        week_key=week_key,
        category=fan_art,
        headline="Summer Sketch Festival",
        is_auto=False,
    )

    result = pick_apex_spotlight(now=NOW)
    assert result is not None
    assert result.pk == manual.pk
    assert result.category_id == fan_art.id
    assert result.is_auto is False
    assert result.headline == "Summer Sketch Festival"


@pytest.mark.django_db
def test_pick_apex_spotlight_returns_none_when_no_recent_posts():
    PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    assert pick_apex_spotlight(now=NOW) is None
    assert ApexSpotlight.objects.count() == 0


@pytest.mark.django_db
def test_gallery_api_returns_spotlight_on_every_page_and_null_when_absent(fake_valkey):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("gallery_spot_author", now=timezone.now())
    for i in range(3):
        _make_post(
            author,
            cat,
            created_at=timezone.now() - timedelta(hours=i + 1),
            apex_shards_count=30 - i * 5,
        )
    rebuild_gallery_sets("top")

    client = Client()
    # Absent spotlight -> null.
    resp_none = client.get(f"{GALLERY_URL}?lane=top&limit=2")
    assert resp_none.status_code == 200
    assert resp_none.json()["spotlight"] is None

    # Create spotlight for current week (clear sentinel cache as admin would).
    week_key = period_key_for("weekly", timezone.now())
    ApexSpotlight.objects.create(
        week_key=week_key,
        category=cat,
        headline="Inktober Showcase",
        is_auto=False,
    )
    invalidate_spotlight_cache([week_key])

    page1 = client.get(f"{GALLERY_URL}?lane=top&limit=2")
    assert page1.status_code == 200
    body1 = page1.json()
    assert body1["spotlight"] == {
        "week_key": week_key,
        "category": {
            "id": cat.id,
            "name": cat.name,
            "slug": cat.slug,
            "is_gallery_eligible": True,
            "is_ai_category": False,
            "is_war_eligible": False,
        },
        "headline": "Inktober Showcase",
    }
    assert body1["next_cursor"] is not None

    page2 = client.get(f"{GALLERY_URL}?lane=top&limit=2&cursor={body1['next_cursor']}")
    assert page2.status_code == 200
    assert page2.json()["spotlight"] == body1["spotlight"]


@pytest.mark.django_db
def test_get_current_spotlight_hides_inactive_or_ineligible_category():
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    week_key = period_key_for("weekly", NOW)
    ApexSpotlight.objects.create(week_key=week_key, category=cat, headline="Featured")

    PostCategory.objects.filter(pk=cat.pk).update(is_active=False)
    assert get_current_spotlight(now=NOW) is None


@pytest.mark.django_db
def test_spotlight_admin_save_and_delete_clear_cache_immediately(
    fake_valkey, django_capture_on_commit_callbacks
):
    cat1 = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    cat2 = PostCategory.objects.create(
        name="Cosplay", slug="cosplay", is_active=True, is_gallery_eligible=True
    )
    rebuild_gallery_sets("trending")

    week_key = period_key_for("weekly", timezone.now())
    spotlight = ApexSpotlight.objects.create(
        week_key=week_key, category=cat1, headline="Old Headline", is_auto=True
    )

    client = Client()
    # Warm both page-1 and spotlight caches.
    first = client.get(GALLERY_URL)
    assert first.status_code == 200
    assert first.json()["spotlight"]["headline"] == "Old Headline"
    assert first.json()["spotlight"]["category"]["slug"] == "fan-art"

    admin_obj = ApexSpotlightAdmin(ApexSpotlight, AdminSite())
    req = RequestFactory().post("/admin/posts/apexspotlight/")

    # Admin edits headline & category -> immediately visible in API.
    spotlight.category = cat2
    spotlight.headline = "Fresh Admin Headline"
    with django_capture_on_commit_callbacks(execute=True):
        admin_obj.save_model(req, spotlight, form=None, change=True)

    after_save = client.get(GALLERY_URL)
    assert after_save.status_code == 200
    assert after_save.json()["spotlight"]["headline"] == "Fresh Admin Headline"
    assert after_save.json()["spotlight"]["category"]["slug"] == "cosplay"

    # Admin deletes spotlight -> immediately null in API.
    with django_capture_on_commit_callbacks(execute=True):
        admin_obj.delete_model(req, spotlight)

    after_delete = client.get(GALLERY_URL)
    assert after_delete.status_code == 200
    assert after_delete.json()["spotlight"] is None

    # Admin bulk-deletes spotlight -> immediately null in API.
    spotlight2 = ApexSpotlight.objects.create(
        week_key=week_key, category=cat1, headline="Bulk Test", is_auto=False
    )
    with django_capture_on_commit_callbacks(execute=True):
        admin_obj.save_model(req, spotlight2, form=None, change=True)
    assert client.get(GALLERY_URL).json()["spotlight"]["headline"] == "Bulk Test"

    with django_capture_on_commit_callbacks(execute=True):
        admin_obj.delete_queryset(req, ApexSpotlight.objects.filter(pk=spotlight2.pk))
    assert client.get(GALLERY_URL).json()["spotlight"] is None


@pytest.mark.django_db
def test_spotlight_beat_schedule_and_task():
    entry = settings.CELERY_BEAT_SCHEDULE["apex-spotlight"]
    assert entry["task"] == "apps.posts.tasks.pick_apex_spotlight_task"
    assert entry["schedule"] == crontab(minute=5, hour=0, day_of_week="mon")

    # Empty DB -> task returns None.
    assert pick_apex_spotlight_task() is None

    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("task_author", now=timezone.now())
    _make_post(author, cat, created_at=timezone.now() - timedelta(hours=3))

    assert pick_apex_spotlight_task() == cat.slug


@pytest.mark.django_db
def test_spotlight_in_flight_reader_cannot_restore_stale_value():
    from django.core.cache import cache

    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    week_key = period_key_for("weekly", NOW)
    row = ApexSpotlight.objects.create(week_key=week_key, category=cat, headline="Old")

    # Simulate reader capturing generation before admin update.
    old_ver = cache.get(APEX_SPOTLIGHT_CACHE_VER_KEY, 1)
    old_key = spotlight_cache_key(week_key, old_ver)

    # Admin updates spotlight and advances generation.
    row.headline = "New"
    row.save(update_fields=["headline"])
    invalidate_spotlight_cache([week_key])

    # In-flight reader writes stale snapshot back to the old generation key.
    cache.set(
        old_key,
        {
            "week_key": week_key,
            "category": {
                "id": cat.id,
                "name": cat.name,
                "slug": cat.slug,
                "is_gallery_eligible": True,
                "is_ai_category": False,
                "is_war_eligible": False,
            },
            "headline": "Old",
        },
        300,
    )

    # Subsequent reads use the new generation and see "New", not "Old".
    fresh = get_current_spotlight(now=NOW)
    assert fresh is not None
    assert fresh["headline"] == "New"
