"""Apex ranking paths respect apex_status and provenance (gallery, feed boost, Hall of Fame)."""

from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from django.test import Client
from django.utils import timezone

from apps.media.models import MediaUpload
from apps.posts import apex_services, shard_store
from apps.posts.apex_keys import gallery_zset_key
from apps.posts.apex_services import compute_hall_of_fame, rebuild_gallery_sets
from apps.posts.models import HallOfFameEntry, Post, PostCategory, SoulShard
from apps.posts.periods import period_bounds
from apps.posts.services import exclude_post, hold_post
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

GALLERY_URL = "/api/posts/apex/gallery"
KEY = "2026-W20"
START, END = period_bounds("weekly", KEY)
P = Post.Provenance
S = Post.ApexStatus

# title -> (provenance, apex_status, in the AI category, may compete)
CASES = {
    "original": (P.ORIGINAL, S.ELIGIBLE, False, True),
    "ai in ai": (P.AI_GENERATED, S.ELIGIBLE, True, True),
    "assisted in ai": (P.AI_ASSISTED, S.ELIGIBLE, True, True),
    "ai in art": (P.AI_GENERATED, S.ELIGIBLE, False, False),
    "assisted in art": (P.AI_ASSISTED, S.ELIGIBLE, False, False),
    "repost": (P.REPOST, S.ELIGIBLE, False, False),
    "repost in ai": (P.REPOST, S.ELIGIBLE, True, False),
    "held": (P.ORIGINAL, S.HELD, False, False),
    "excluded": (P.ORIGINAL, S.EXCLUDED, False, False),
}
ALLOWED = {title for title, case in CASES.items() if case[3]}


@pytest.fixture(autouse=True)
def _apex_settings(settings):
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 7
    settings.APEX_MIN_SHARDS_EARNED = 10
    settings.APEX_HOF_MIN_UNIQUE_SHARDERS = 2
    settings.APEX_HOF_TOP_N = 10


@pytest.fixture
def categories():
    return {
        is_ai: PostCategory.objects.create(
            name=slug, slug=slug, is_gallery_eligible=True, is_ai_category=is_ai
        )
        for slug, is_ai in (("fan-art", False), ("ai-art", True))
    }


def _artist():
    return UserFactory(date_joined=START - timedelta(days=60), shards_earned=20)


@pytest.fixture
def posts(categories):
    author = _artist()
    return {
        title: Post.objects.create(
            author=author,
            category=categories[is_ai],
            title=title,
            image_url="https://media.test/posts/1/a.webp",
            include_in_gallery=True,
            provenance=provenance,
            apex_status=status,
            apex_shards_count=5,
        )
        for title, (provenance, status, is_ai, _) in CASES.items()
    }


def _titles(url: str) -> set[str]:
    response = Client().get(url)
    assert response.status_code == 200
    return {item["title"] for item in response.json()["items"]}


@pytest.mark.parametrize("lane", ["trending", "top"])
def test_gallery_sets_hold_only_competing_posts(fake_valkey, posts, lane):
    rebuild_gallery_sets(lane)
    members = {int(m) for m in fake_valkey.zrange(gallery_zset_key("all", lane), 0, -1)}
    assert members == {posts[title].id for title in ALLOWED}
    assert _titles(f"{GALLERY_URL}?lane={lane}") == ALLOWED


def test_gallery_postgres_fallback_applies_the_same_rules(posts):
    assert _titles(GALLERY_URL) == ALLOWED
    assert _titles(f"{GALLERY_URL}?category=fan-art") == {"original"}
    assert _titles(f"{GALLERY_URL}?category=ai-art") == {"ai in ai", "assisted in ai"}


def test_live_gallery_check_drops_disallowed_posts_from_a_stale_set(fake_valkey, posts):
    rebuild_gallery_sets("trending")
    fake_valkey.zadd(gallery_zset_key("all", "trending"), {str(p.id): 1.0 for p in posts.values()})
    assert _titles(GALLERY_URL) == ALLOWED


@pytest.mark.parametrize("title", ["repost", "ai in art", "held"])
def test_feed_boost_skips_disallowed_posts_from_a_stale_set(fake_valkey, posts, title):
    fake_valkey.zadd(gallery_zset_key("all", "trending"), {str(posts[title].id): 9.0})
    Post.objects.filter(pk=posts["original"].pk).update(created_at=timezone.now())
    items = Client().get("/api/posts/?limit=1").json()["items"]
    assert not any(item["is_boosted"] for item in items)


def test_hall_of_fame_ranks_only_competing_posts(posts):
    voters = [UserFactory() for _ in range(3)]
    for post in posts.values():
        SoulShard.objects.bulk_create(
            [SoulShard(post=post, user=u, counts_for_apex=True) for u in voters]
        )
    SoulShard.objects.update(created_at=START + timedelta(days=1))

    compute_hall_of_fame("weekly", KEY, now=END + timedelta(hours=1))

    def winners(scope):
        rows = HallOfFameEntry.objects.filter(scope=scope)
        return set(rows.values_list("post__title", flat=True))

    assert winners("all") == ALLOWED
    assert winners("fan-art") == {"original"}
    assert winners("ai-art") == {"ai in ai", "assisted in ai"}


@pytest.mark.parametrize("change", [hold_post, exclude_post])
def test_hold_and_exclude_leave_every_gallery_set_at_once(
    fake_valkey, posts, change, django_capture_on_commit_callbacks
):
    post = posts["original"]
    keys = [gallery_zset_key(s, ln) for s in ("all", "fan-art") for ln in ("trending", "top")]
    for lane in ("trending", "top"):
        rebuild_gallery_sets(lane)
    assert all(fake_valkey.zscore(key, post.id) is not None for key in keys)

    with django_capture_on_commit_callbacks(execute=True):
        change(post, "stolen")

    assert all(fake_valkey.zscore(key, post.id) is None for key in keys)
    # Other posts stay until the next rebuild.
    assert fake_valkey.zscore(gallery_zset_key("all", "top"), posts["ai in ai"].id) is not None


def test_a_post_held_through_the_admin_leaves_the_gallery_immediately(
    fake_valkey, posts, admin_client, django_capture_on_commit_callbacks
):
    rebuild_gallery_sets("trending")
    assert "original" in _titles(GALLERY_URL)  # also warms the cached first page
    with django_capture_on_commit_callbacks(execute=True):
        admin_client.post(
            "/admin/posts/post/",
            {"action": "hold_from_apex", "_selected_action": [posts["original"].pk]},
        )
    key = gallery_zset_key("all", "trending")
    assert fake_valkey.zscore(key, posts["original"].id) is None
    assert "original" not in _titles(GALLERY_URL)


@pytest.mark.parametrize("broken", [False, True])
def test_hold_survives_a_missing_or_failing_valkey(
    posts, monkeypatch, broken, django_capture_on_commit_callbacks
):
    client = MagicMock()
    client.pipeline.side_effect = ConnectionError("valkey down")
    monkeypatch.setattr(shard_store, "get_client", lambda: client if broken else None)
    with django_capture_on_commit_callbacks(execute=True):
        assert hold_post(posts["original"], "x") is True
    posts["original"].refresh_from_db()
    assert posts["original"].apex_status == S.HELD


def test_ai_work_can_opt_in_only_in_ai_categories(posts, client):
    """The same rule as provenance_apex_q, or the opt-in would succeed and show nothing."""
    client.force_login(posts["original"].author)
    for title, may_enter in (("ai in art", False), ("assisted in art", False), ("ai in ai", True)):
        response = client.patch(
            f"/api/posts/{posts[title].public_id}",
            {"include_in_gallery": True},
            content_type="application/json",
        )
        assert response.status_code == (200 if may_enter else 422)
        assert may_enter or response.json()["code"] == "gallery_ai_category"


def test_reposts_cannot_opt_in_on_create_or_edit(categories, posts, client):
    author = posts["repost"].author
    client.force_login(author)
    upload = MediaUpload.objects.create(
        owner=author, kind="post", status="ready", content_type="image/png", result_key="posts/1/a"
    )
    created = client.post(
        "/api/posts/",
        {
            "title": "Found this",
            "category_slug": "fan-art",
            "image_upload_id": str(upload.id),
            "provenance": "repost",
            "source_url": "https://www.pixiv.net/artworks/1",
            "include_in_gallery": True,
        },
        content_type="application/json",
    )
    edited = client.patch(
        f"/api/posts/{posts['repost'].public_id}",
        {"include_in_gallery": True},
        content_type="application/json",
    )
    for response in (created, edited):
        assert response.status_code == 422
        assert response.json()["code"] == "gallery_repost"
        assert response.json()["message"] == "Reposts can't enter the Apex Gallery."


def test_a_post_held_during_a_rebuild_is_not_put_back(
    fake_valkey, posts, monkeypatch, django_capture_on_commit_callbacks
):
    held = posts["original"]
    real_candidates = apex_services.gallery_candidates

    def hold_after_the_read(*args, **kwargs):
        candidates = list(real_candidates(*args, **kwargs))
        with django_capture_on_commit_callbacks(execute=True):
            hold_post(held, "stolen")
        return candidates

    monkeypatch.setattr(apex_services, "gallery_candidates", hold_after_the_read)
    rebuild_gallery_sets("top")
    for scope in ("all", "fan-art"):
        assert fake_valkey.zscore(gallery_zset_key(scope, "top"), held.id) is None
    assert fake_valkey.zcard(gallery_zset_key("all", "top")) == len(ALLOWED) - 1


@pytest.mark.parametrize("with_valkey", [True, False])
def test_holding_the_top_post_does_not_make_pagination_skip_one(
    posts, request, with_valkey, django_capture_on_commit_callbacks
):
    if with_valkey:
        request.getfixturevalue("fake_valkey")
        rebuild_gallery_sets("top")
    client = Client()

    def walk():
        seen, cursor = [], None
        while True:
            params = {"lane": "top", "limit": 1, **({"cursor": cursor} if cursor else {})}
            page = client.get(GALLERY_URL, params).json()
            seen += [item["title"] for item in page["items"]]
            cursor = page["next_cursor"]
            if cursor is None:
                return seen

    before = walk()  # caches the first page
    assert set(before) == ALLOWED
    with django_capture_on_commit_callbacks(execute=True):
        hold_post(posts[before[0]], "stolen")
    assert walk() == before[1:]
