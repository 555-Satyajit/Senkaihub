"""Tests for GET /api/posts/apex/gallery (Valkey path, Postgres fallback, caching, viewer state)."""

import base64
from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from apps.posts import shard_store
from apps.posts.apex_keys import APEX_GALLERY_CACHE_VER_KEY
from apps.posts.apex_services import gallery_built_key, gallery_zset_key, rebuild_gallery_sets
from apps.posts.models import PollOption, PollVote, Post, PostBookmark, PostCategory, SoulShard
from apps.users.tests.factories import UserFactory

User = get_user_model()

IMAGE_URL = "https://media.example.com/posts/1/art.webp"
GALLERY_URL = "/api/posts/apex/gallery"


@pytest.fixture(autouse=True)
def _apex_default_settings(settings):
    """Pin default Apex thresholds so local .env overrides cannot break baseline tests."""
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 7
    settings.APEX_MIN_SHARDS_EARNED = 10
    settings.APEX_TRENDING_WINDOW_DAYS = 14
    settings.APEX_GALLERY_PAGE_CACHE_TTL = 60


def _make_user(
    username: str,
    *,
    age_days: int = 30,
    shards_earned: int = 20,
    is_private: bool = False,
    is_active: bool = True,
):
    now = timezone.now()
    return UserFactory(
        username=username,
        email=f"{username}@example.com",
        date_joined=now - timedelta(days=age_days),
        shards_earned=shards_earned,
        is_private=is_private,
        is_active=is_active,
    )


def _make_post(
    author,
    category: PostCategory,
    *,
    title: str = "Art Piece",
    image_url: str = IMAGE_URL,
    include_in_gallery: bool = True,
    apex_shards_count: int = 10,
    views_count: int = 100,
    age_hours: float = 2.0,
) -> Post:
    post = Post.objects.create(
        author=author,
        category=category,
        title=title,
        image_url=image_url,
        include_in_gallery=include_in_gallery,
        apex_shards_count=apex_shards_count,
        likes_count=apex_shards_count,
        views_count=views_count,
    )
    Post.objects.filter(pk=post.pk).update(created_at=timezone.now() - timedelta(hours=age_hours))
    post.refresh_from_db()
    return post


@pytest.mark.django_db
def test_gallery_valkey_trending_and_top_order(fake_valkey):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist1")

    # Old post with many shards wins "top"; fresh post with moderate shards wins "trending".
    old_top = _make_post(author, cat, title="Old Top", apex_shards_count=100, age_hours=24 * 30)
    fresh_hot = _make_post(author, cat, title="Fresh Hot", apex_shards_count=20, age_hours=1)
    fresh_cool = _make_post(author, cat, title="Fresh Cool", apex_shards_count=5, age_hours=10)

    rebuild_gallery_sets("trending")
    rebuild_gallery_sets("top")

    client = Client()
    trending_resp = client.get(f"{GALLERY_URL}?lane=trending")
    assert trending_resp.status_code == 200
    trending_data = trending_resp.json()
    assert trending_data["spotlight"] is None
    assert [item["public_id"] for item in trending_data["items"]] == [
        str(fresh_hot.public_id),
        str(fresh_cool.public_id),
    ]
    assert trending_data["next_cursor"] is None

    top_resp = client.get(f"{GALLERY_URL}?lane=top")
    assert top_resp.status_code == 200
    assert [item["public_id"] for item in top_resp.json()["items"]] == [
        str(old_top.public_id),
        str(fresh_hot.public_id),
        str(fresh_cool.public_id),
    ]


@pytest.mark.django_db
def test_gallery_category_filter_and_empty_category(fake_valkey):
    fan_art = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    cosplay = PostCategory.objects.create(
        name="Cosplay", slug="cosplay", is_active=True, is_gallery_eligible=True
    )
    empty_cat = PostCategory.objects.create(
        name="AMV", slug="amv", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist_cat")
    p1 = _make_post(author, fan_art, title="FanArt 1", apex_shards_count=15)
    p2 = _make_post(author, cosplay, title="Cosplay 1", apex_shards_count=25)

    rebuild_gallery_sets("trending")

    client = Client()
    resp_fan = client.get(f"{GALLERY_URL}?category={fan_art.slug}&lane=trending")
    assert resp_fan.status_code == 200
    assert [item["public_id"] for item in resp_fan.json()["items"]] == [str(p1.public_id)]

    resp_cos = client.get(f"{GALLERY_URL}?category={cosplay.slug}&lane=trending")
    assert resp_cos.status_code == 200
    assert [item["public_id"] for item in resp_cos.json()["items"]] == [str(p2.public_id)]

    resp_empty = client.get(f"{GALLERY_URL}?category={empty_cat.slug}&lane=trending")
    assert resp_empty.status_code == 200
    assert resp_empty.json()["items"] == []
    assert resp_empty.json()["next_cursor"] is None


@pytest.mark.django_db
def test_gallery_pagination_roundtrip(fake_valkey):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist_page")
    posts = [
        _make_post(author, cat, title=f"P{i}", apex_shards_count=50 - i * 5, age_hours=2)
        for i in range(5)
    ]
    rebuild_gallery_sets("top")

    client = Client()
    seen: list[str] = []
    cursor = None
    pages = 0
    while True:
        url = f"{GALLERY_URL}?lane=top&limit=2"
        if cursor:
            url += f"&cursor={cursor}"
        resp = client.get(url)
        assert resp.status_code == 200
        body = resp.json()
        seen.extend(item["public_id"] for item in body["items"])
        cursor = body["next_cursor"]
        pages += 1
        if cursor is None:
            break

    assert pages == 3
    assert seen == [str(p.public_id) for p in posts]


@pytest.mark.django_db
def test_gallery_fallback_matches_valkey_order_and_enqueues_once(fake_valkey, monkeypatch):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist_fb")
    _make_post(author, cat, title="P1", apex_shards_count=30, age_hours=1)
    _make_post(author, cat, title="P2", apex_shards_count=10, age_hours=1)
    _make_post(author, cat, title="P3", apex_shards_count=50, age_hours=48)

    delay_mock = MagicMock()
    monkeypatch.setattr("apps.posts.tasks.refresh_apex_gallery_scores_task.delay", delay_mock)

    client = Client()

    # 1) Valkey client exists, but built marker is missing → Postgres fallback + enqueue once.
    fb_resp = client.get(f"{GALLERY_URL}?lane=top")
    assert fb_resp.status_code == 200
    fb_ids = [item["public_id"] for item in fb_resp.json()["items"]]
    assert delay_mock.call_count == 1
    delay_mock.assert_called_with("top")

    # Second uncached call (different limit) within 60s lock must NOT re-enqueue.
    fb_resp_2 = client.get(f"{GALLERY_URL}?lane=top&limit=10")
    assert fb_resp_2.status_code == 200
    assert delay_mock.call_count == 1

    # 2) No Valkey client at all (LocMemCache) → same order, no rebuild enqueued.
    cache.clear()
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    no_client_resp = client.get(f"{GALLERY_URL}?lane=top")
    assert no_client_resp.status_code == 200
    assert [item["public_id"] for item in no_client_resp.json()["items"]] == fb_ids
    assert delay_mock.call_count == 1

    # 3) Real Valkey path after rebuild → identical order.
    cache.clear()
    monkeypatch.setattr(shard_store, "get_client", lambda: fake_valkey)
    rebuild_gallery_sets("top")
    assert fake_valkey.exists(gallery_built_key("top"))
    valkey_resp = client.get(f"{GALLERY_URL}?lane=top")
    assert valkey_resp.status_code == 200
    assert [item["public_id"] for item in valkey_resp.json()["items"]] == fb_ids


@pytest.mark.django_db
def test_gallery_valkey_error_falls_back_gracefully(monkeypatch):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist_err")
    post = _make_post(author, cat, title="Resilient", apex_shards_count=15)

    broken = MagicMock()
    broken.exists.side_effect = RuntimeError("valkey down")
    monkeypatch.setattr(shard_store, "get_client", lambda: broken)

    resp = Client().get(f"{GALLERY_URL}?lane=trending")
    assert resp.status_code == 200
    assert [item["public_id"] for item in resp.json()["items"]] == [str(post.public_id)]


@pytest.mark.django_db
def test_gallery_validation_errors(fake_valkey):
    PostCategory.objects.create(
        name="Discussion", slug="discussion", is_active=True, is_gallery_eligible=False
    )
    PostCategory.objects.create(
        name="Archived Art", slug="archived-art", is_active=False, is_gallery_eligible=True
    )
    rebuild_gallery_sets("trending")

    client = Client()
    for slug in ("does-not-exist", "discussion", "archived-art"):
        resp = client.get(f"{GALLERY_URL}?category={slug}")
        assert resp.status_code == 404
        assert resp.json()["message"] == "Unknown gallery category."

    bad_lane = client.get(f"{GALLERY_URL}?lane=hot")
    assert bad_lane.status_code == 422

    bad_cursors = [
        "not-base64!!!",
        base64.urlsafe_b64encode(b"x:10").decode(),
        base64.urlsafe_b64encode(b"o:-5").decode(),
        base64.urlsafe_b64encode(b"o:abc").decode(),
        "",
    ]
    for bad_cursor in bad_cursors:
        resp = client.get(f"{GALLERY_URL}?cursor={bad_cursor}")
        assert resp.status_code == 400
        assert resp.json()["message"] == "Invalid cursor."


@pytest.mark.django_db
def test_gallery_private_author_disappears_immediately_after_rebuild(fake_valkey):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    private_soon = _make_user("going_private")
    public_artist = _make_user("staying_public")

    p_priv = _make_post(private_soon, cat, title="Going Private", apex_shards_count=50)
    p_pub = _make_post(public_artist, cat, title="Public", apex_shards_count=10)
    rebuild_gallery_sets("top")
    assert fake_valkey.zcard(gallery_zset_key("all", "top")) == 2

    # Author turns private AFTER the Valkey rebuild (post id is still in ZSET).
    User.objects.filter(pk=private_soon.pk).update(is_private=True)

    resp = Client().get(f"{GALLERY_URL}?lane=top")
    assert resp.status_code == 200
    assert [item["public_id"] for item in resp.json()["items"]] == [str(p_pub.public_id)]
    assert str(p_priv.public_id) not in [item["public_id"] for item in resp.json()["items"]]


@pytest.mark.django_db
def test_gallery_viewer_state_overlaid_and_not_leaked_in_cache(fake_valkey):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist_vs")
    viewer = _make_user("viewer_vs")
    other = _make_user("other_vs")

    p1 = _make_post(author, cat, title="Post 1", apex_shards_count=30)
    p2 = _make_post(author, cat, title="Post 2", apex_shards_count=10)
    opt = PollOption.objects.create(post=p1, text="Option A", order=0)

    SoulShard.objects.create(post=p1, user=viewer)
    PostBookmark.objects.create(post=p2, user=viewer)
    PollVote.objects.create(post=p1, option=opt, user=viewer)
    rebuild_gallery_sets("top")

    # Authenticated viewer populates page-1 cache and sees their own state.
    auth_client = Client()
    auth_client.force_login(viewer)
    auth_resp = auth_client.get(f"{GALLERY_URL}?lane=top")
    assert auth_resp.status_code == 200
    items = {item["public_id"]: item for item in auth_resp.json()["items"]}
    assert items[str(p1.public_id)]["is_sharded"] is True
    assert items[str(p1.public_id)]["is_bookmarked"] is False
    assert items[str(p1.public_id)]["user_vote_option_id"] == opt.id
    assert items[str(p2.public_id)]["is_sharded"] is False
    assert items[str(p2.public_id)]["is_bookmarked"] is True

    # Anonymous viewer hits the same page-1 cache and sees all viewer flags as False/None.
    anon_resp = Client().get(f"{GALLERY_URL}?lane=top")
    assert anon_resp.status_code == 200
    anon_items = {item["public_id"]: item for item in anon_resp.json()["items"]}
    assert anon_items[str(p1.public_id)]["is_sharded"] is False
    assert anon_items[str(p1.public_id)]["user_vote_option_id"] is None
    assert anon_items[str(p2.public_id)]["is_bookmarked"] is False

    # Another authenticated viewer also sees False/None.
    other_client = Client()
    other_client.force_login(other)
    other_resp = other_client.get(f"{GALLERY_URL}?lane=top")
    assert other_resp.status_code == 200
    other_items = {item["public_id"]: item for item in other_resp.json()["items"]}
    assert other_items[str(p1.public_id)]["is_sharded"] is False
    assert other_items[str(p2.public_id)]["is_bookmarked"] is False


@pytest.mark.django_db
def test_a_deleted_accounts_art_is_not_in_a_page_loaded_from_an_old_ranking(fake_valkey):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist_leaving")
    _make_post(author, cat, title="Going", apex_shards_count=20)
    rebuild_gallery_sets("trending")
    url = f"{GALLERY_URL}?category={cat.slug}&lane=trending"
    assert len(Client().get(url).json()["items"]) == 1
    author.deletion_requested_at = timezone.now()
    author.save()
    # The ranking still has the post, and a page that isn't cached isn't filtered again.
    cache.set(APEX_GALLERY_CACHE_VER_KEY, "bumped", timeout=None)
    assert Client().get(url).json()["items"] == []


@pytest.mark.django_db
def test_gallery_page1_served_from_cache(fake_valkey, django_assert_num_queries, monkeypatch):
    from apps.posts import apex_selectors

    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist_cache")
    _make_post(author, cat, title="Cached Art", apex_shards_count=20)
    rebuild_gallery_sets("trending")

    client = Client()
    # First call warms page-1 cache, active categories cache, and spotlight sentinel cache.
    first = client.get(f"{GALLERY_URL}?category={cat.slug}&lane=trending")
    assert first.status_code == 200
    assert len(first.json()["items"]) == 1

    # Second call skips _load_gallery_page and runs only the 1 PK visibility recheck query.
    load_spy = MagicMock(side_effect=AssertionError("should not reload cached page 1"))
    monkeypatch.setattr(apex_selectors, "_load_gallery_page", load_spy)
    with django_assert_num_queries(1):
        second = client.get(f"{GALLERY_URL}?category={cat.slug}&lane=trending")
    assert second.status_code == 200
    assert second.json() == first.json()
    assert load_spy.call_count == 0

    # Bumping cache version forces a fresh load.
    monkeypatch.undo()
    cache.set(APEX_GALLERY_CACHE_VER_KEY, "bumped", timeout=None)
    p_new = _make_post(author, cat, title="New Art", apex_shards_count=50)
    rebuild_gallery_sets("trending")
    third = client.get(f"{GALLERY_URL}?category={cat.slug}&lane=trending")
    assert third.status_code == 200
    assert str(p_new.public_id) in [item["public_id"] for item in third.json()["items"]]


@pytest.mark.django_db
def test_gallery_excludes_held_and_excluded_posts(fake_valkey, monkeypatch):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist_status")
    eligible = _make_post(author, cat, title="Eligible", apex_shards_count=10)
    held = _make_post(author, cat, title="Held", apex_shards_count=50)
    excluded = _make_post(author, cat, title="Excluded", apex_shards_count=80)
    Post.objects.filter(pk=held.pk).update(apex_status=Post.ApexStatus.HELD)
    Post.objects.filter(pk=excluded.pk).update(apex_status=Post.ApexStatus.EXCLUDED)

    client = Client()
    # Valkey rebuild excludes held/excluded posts.
    rebuild_gallery_sets("top")
    resp = client.get(f"{GALLERY_URL}?lane=top")
    assert resp.status_code == 200
    assert [item["public_id"] for item in resp.json()["items"]] == [str(eligible.public_id)]

    # Postgres fallback also excludes held/excluded posts.
    cache.clear()
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    fb_resp = client.get(f"{GALLERY_URL}?lane=top")
    assert fb_resp.status_code == 200
    assert [item["public_id"] for item in fb_resp.json()["items"]] == [str(eligible.public_id)]


@pytest.mark.django_db
def test_gallery_warm_cache_hides_private_deleted_opted_out_and_held_posts(fake_valkey):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    a_keep = _make_user("keep_artist")
    a_priv = _make_user("priv_artist")
    viewer = _make_user("warm_viewer")

    p_keep = _make_post(a_keep, cat, title="Keep", apex_shards_count=10)
    _make_post(a_priv, cat, title="Priv", apex_shards_count=50)
    p_del = _make_post(a_keep, cat, title="Del", apex_shards_count=40)
    p_opt = _make_post(a_keep, cat, title="OptOut", apex_shards_count=30)
    p_held = _make_post(a_keep, cat, title="Held", apex_shards_count=20)
    SoulShard.objects.create(post=p_keep, user=viewer)
    rebuild_gallery_sets("top")

    # Warm page-1 cache with all 5 posts.
    anon = Client()
    warm = anon.get(f"{GALLERY_URL}?lane=top")
    assert warm.status_code == 200
    assert len(warm.json()["items"]) == 5

    # Mutate after page 1 is already cached (without clearing cache or rebuilding ZSET).
    User.objects.filter(pk=a_priv.pk).update(is_private=True)
    Post.objects.filter(pk=p_del.pk).delete()
    Post.objects.filter(pk=p_opt.pk).update(include_in_gallery=False)
    Post.objects.filter(pk=p_held.pk).update(apex_status=Post.ApexStatus.HELD)

    # Warm cache drops all 4 invalid posts and overlays viewer state cleanly.
    auth = Client()
    auth.force_login(viewer)
    after = auth.get(f"{GALLERY_URL}?lane=top")
    assert after.status_code == 200
    items = after.json()["items"]
    assert [item["public_id"] for item in items] == [str(p_keep.public_id)]
    assert items[0]["is_sharded"] is True


@pytest.mark.django_db
def test_gallery_cache_outage_falls_back_to_postgres(monkeypatch):
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("outage_artist")
    post = _make_post(author, cat, title="Survives Outage", apex_shards_count=15)

    def _boom(*args, **kwargs):
        raise ConnectionError("valkey unreachable")

    monkeypatch.setattr(shard_store, "get_client", _boom)
    monkeypatch.setattr(cache, "get", _boom)
    monkeypatch.setattr(cache, "set", _boom)
    monkeypatch.setattr(cache, "add", _boom)

    resp = Client().get(f"{GALLERY_URL}?category={cat.slug}&lane=trending")
    assert resp.status_code == 200
    assert [item["public_id"] for item in resp.json()["items"]] == [str(post.public_id)]
