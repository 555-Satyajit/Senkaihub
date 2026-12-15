"""Tests for Apex Art Gallery scoring, candidate filtering, and Valkey sorted-set rebuilds."""

from datetime import UTC, datetime, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.posts import apex_services, shard_store
from apps.posts.apex_services import (
    gallery_built_key,
    gallery_candidates,
    gallery_lock_key,
    gallery_zset_key,
    rebuild_gallery_sets,
    score_top,
    score_trending,
)
from apps.posts.models import Post, PostCategory, PostComment
from apps.posts.tasks import refresh_apex_gallery_scores_task

User = get_user_model()

NOW = datetime(2026, 6, 15, 12, 0, tzinfo=UTC)
IMAGE_URL = "https://media.example.com/posts/1/art.webp"


@pytest.fixture(autouse=True)
def _apex_default_settings(settings):
    """Pin default Apex thresholds so local .env overrides cannot break baseline tests."""
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 7
    settings.APEX_MIN_SHARDS_EARNED = 10
    settings.APEX_TRENDING_WINDOW_DAYS = 14


def _make_user(
    username: str,
    *,
    age_days: int = 30,
    shards_earned: int = 20,
    is_private: bool = False,
    is_active: bool = True,
    now: datetime = NOW,
):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="pw",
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
    created_at: datetime = NOW - timedelta(hours=2),
) -> Post:
    post = Post.objects.create(
        author=author,
        category=category,
        title=title,
        image_url=image_url,
        include_in_gallery=include_in_gallery,
        apex_shards_count=apex_shards_count,
        views_count=views_count,
    )
    Post.objects.filter(pk=post.pk).update(created_at=created_at)
    post.refresh_from_db()
    return post


# --- Pure scoring functions ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("shards", "comments", "views", "age_hours", "expected_trending", "expected_top"),
    [
        # 1. Standard case (views below cap: 50*10 + 500 = 1000)
        # (3*10 + 2*5 + 0.1*400) / (2 + 2)**1.5 = 80 / 8 = 10.0
        (10, 5, 400, 2.0, 10.0, 10_000_010.0),
        # 2. View-cap case (views 5000 > cap 50*4 + 500 = 700)
        # (3*4 + 2*3 + 0.1*700) / (7 + 2)**1.5 = 88 / 27
        (4, 3, 5000, 7.0, 88.0 / 27.0, 4_000_006.0),
        # 3. Zero-shard fresh post (cap = 500, views 200 <= 500)
        # (0 + 2*4 + 0.1*200) / (0 + 2)**1.5 = 28 / (2**1.5)
        (0, 4, 200, 0.0, 28.0 / (2.0**1.5), 8.0),
    ],
)
def test_score_trending_and_top_match_hand_computed_values(
    shards, comments, views, age_hours, expected_trending, expected_top
):
    created_at = NOW - timedelta(hours=age_hours)
    assert score_trending(shards, comments, views, created_at, NOW) == pytest.approx(
        expected_trending
    )
    assert score_top(shards, comments) == pytest.approx(expected_top)


def test_score_trending_clamps_future_timestamp_to_zero_age():
    future = NOW + timedelta(minutes=5)
    assert score_trending(10, 0, 0, future, NOW) == pytest.approx(
        score_trending(10, 0, 0, NOW, NOW)
    )


def test_fresh_post_beats_older_higher_shard_post_in_trending_but_loses_in_top():
    fresh_created = NOW - timedelta(hours=1)
    older_created = NOW - timedelta(days=10)

    fresh_trending = score_trending(
        shards=5, comments=1, views=100, created_at=fresh_created, now=NOW
    )
    older_trending = score_trending(
        shards=40, comments=5, views=500, created_at=older_created, now=NOW
    )
    assert fresh_trending > older_trending

    fresh_top = score_top(shards=5, comments=1)
    older_top = score_top(shards=40, comments=5)
    assert older_top > fresh_top


# --- Candidate filtering & annotations ----------------------------------------------------


@pytest.mark.django_db
def test_gallery_candidates_excludes_every_ineligible_case():
    eligible_cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    non_gallery_cat = PostCategory.objects.create(
        name="Discussion", slug="discussion", is_active=True, is_gallery_eligible=False
    )
    inactive_cat = PostCategory.objects.create(
        name="Archived", slug="archived", is_active=False, is_gallery_eligible=True
    )

    good_author = _make_user("good_author")
    private_author = _make_user("private_author", is_private=True)
    inactive_author = _make_user("inactive_author", is_active=False)
    low_shards_author = _make_user("low_shards", shards_earned=9)
    young_author = _make_user("young_author", age_days=6)

    good_post = _make_post(good_author, eligible_cat, title="Good")
    _make_post(private_author, eligible_cat, title="Private")
    _make_post(inactive_author, eligible_cat, title="Inactive Author")
    _make_post(low_shards_author, eligible_cat, title="Low Shards")
    _make_post(young_author, eligible_cat, title="Young Account")
    _make_post(good_author, eligible_cat, title="No Image", image_url="")
    _make_post(good_author, eligible_cat, title="Not Opted In", include_in_gallery=False)
    _make_post(good_author, non_gallery_cat, title="Non Gallery Cat")
    _make_post(good_author, inactive_cat, title="Inactive Cat")

    for lane in ("trending", "top"):
        ids = list(gallery_candidates(lane, now=NOW).values_list("id", flat=True))
        assert ids == [good_post.id]


@pytest.mark.django_db
def test_gallery_candidates_excludes_self_and_deleted_comments():
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist")
    other1 = _make_user("fan1")
    other2 = _make_user("fan2")
    post = _make_post(author, cat, apex_shards_count=5)

    PostComment.objects.create(post=post, author=author, content="self comment")
    PostComment.objects.create(post=post, author=other1, content="deleted", is_deleted=True)
    PostComment.objects.create(post=post, author=other1, content="valid 1")
    PostComment.objects.create(post=post, author=other2, content="valid 2")

    candidate = gallery_candidates("top", now=NOW).get(pk=post.pk)
    assert candidate.apex_comments == 2


@pytest.mark.django_db
def test_trending_excludes_posts_older_than_14_days_while_top_includes_them():
    cat = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist")
    recent = _make_post(author, cat, created_at=NOW - timedelta(days=13, hours=23))
    old = _make_post(author, cat, created_at=NOW - timedelta(days=14, minutes=1))

    trending_ids = set(gallery_candidates("trending", now=NOW).values_list("id", flat=True))
    top_ids = set(gallery_candidates("top", now=NOW).values_list("id", flat=True))

    assert trending_ids == {recent.id}
    assert top_ids == {recent.id, old.id}


@pytest.mark.django_db
def test_gallery_candidates_filters_by_category_slug():
    art = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    cosplay = PostCategory.objects.create(
        name="Cosplay", slug="cosplay", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist")
    art_post = _make_post(author, art)
    _make_post(author, cosplay)

    ids = list(
        gallery_candidates("top", now=NOW, category_slug="fan-art").values_list("id", flat=True)
    )
    assert ids == [art_post.id]


# --- Valkey sorted-set rebuild ------------------------------------------------------------


@pytest.mark.django_db
def test_rebuild_populates_all_and_category_zsets_in_order_and_sets_built_marker(fake_valkey):
    art = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    cosplay = PostCategory.objects.create(
        name="Cosplay", slug="cosplay", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist")

    # Fresh lower-shard post vs older higher-shard post
    fresh_art = _make_post(
        author, art, apex_shards_count=5, views_count=100, created_at=NOW - timedelta(hours=1)
    )
    older_art = _make_post(
        author, art, apex_shards_count=40, views_count=500, created_at=NOW - timedelta(days=10)
    )
    cosplay_post = _make_post(
        author, cosplay, apex_shards_count=20, views_count=200, created_at=NOW - timedelta(hours=2)
    )

    assert rebuild_gallery_sets("trending", now=NOW) == 3
    assert rebuild_gallery_sets("top", now=NOW) == 3

    # Trending: cosplay_post (20 shards, 2h) > fresh_art (5 shards, 1h) > older_art (40 shards, 10d)
    assert fake_valkey.zrevrange(gallery_zset_key("all", "trending"), 0, -1) == [
        str(cosplay_post.id).encode(),
        str(fresh_art.id).encode(),
        str(older_art.id).encode(),
    ]
    assert fake_valkey.zrevrange(gallery_zset_key("fan-art", "trending"), 0, -1) == [
        str(fresh_art.id).encode(),
        str(older_art.id).encode(),
    ]
    assert fake_valkey.zrevrange(gallery_zset_key("cosplay", "trending"), 0, -1) == [
        str(cosplay_post.id).encode(),
    ]

    # Top: older_art (40) > cosplay_post (20) > fresh_art (5)
    assert fake_valkey.zrevrange(gallery_zset_key("all", "top"), 0, -1) == [
        str(older_art.id).encode(),
        str(cosplay_post.id).encode(),
        str(fresh_art.id).encode(),
    ]
    assert fake_valkey.zrevrange(gallery_zset_key("fan-art", "top"), 0, -1) == [
        str(older_art.id).encode(),
        str(fresh_art.id).encode(),
    ]

    assert fake_valkey.get(gallery_built_key("trending")) == NOW.isoformat().encode()
    assert fake_valkey.get(gallery_built_key("top")) == NOW.isoformat().encode()
    assert fake_valkey.keys("*:tmp") == []


@pytest.mark.django_db
def test_rebuild_deletes_category_key_when_last_candidate_disappears(fake_valkey):
    art = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist")
    post = _make_post(author, art, apex_shards_count=10)

    assert rebuild_gallery_sets("top", now=NOW) == 1
    assert fake_valkey.exists(gallery_zset_key("fan-art", "top")) == 1
    assert fake_valkey.exists(gallery_zset_key("all", "top")) == 1

    # Opt post out of the gallery and rebuild
    Post.objects.filter(pk=post.pk).update(include_in_gallery=False)
    later = NOW + timedelta(minutes=30)
    assert rebuild_gallery_sets("top", now=later) == 0

    assert fake_valkey.exists(gallery_zset_key("fan-art", "top")) == 0
    assert fake_valkey.exists(gallery_zset_key("all", "top")) == 0
    assert fake_valkey.get(gallery_built_key("top")) == later.isoformat().encode()
    assert fake_valkey.keys("*:tmp") == []


@pytest.mark.django_db
def test_rebuild_chunks_zadd_and_leaves_no_tmp_keys(fake_valkey, monkeypatch):
    monkeypatch.setattr(apex_services, "GALLERY_ZADD_CHUNK_SIZE", 2)
    art = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist")
    posts = [_make_post(author, art, apex_shards_count=i + 1) for i in range(5)]

    assert rebuild_gallery_sets("top", now=NOW) == 5
    assert fake_valkey.zcard(gallery_zset_key("all", "top")) == 5
    assert fake_valkey.zcard(gallery_zset_key("fan-art", "top")) == 5
    assert fake_valkey.zrevrange(gallery_zset_key("all", "top"), 0, 0) == [
        str(posts[-1].id).encode()
    ]
    assert fake_valkey.keys("*:tmp") == []


@pytest.mark.django_db
def test_rebuild_returns_zero_when_valkey_is_unavailable(monkeypatch):
    monkeypatch.setattr(shard_store, "get_client", lambda: None)
    assert rebuild_gallery_sets("trending", now=NOW) == 0


@pytest.mark.django_db
def test_rebuild_preserves_category_with_slug_built(fake_valkey):
    built_cat = PostCategory.objects.create(
        name="Built", slug="built", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("builder")
    post = _make_post(author, built_cat, apex_shards_count=12)

    assert rebuild_gallery_sets("top", now=NOW) == 1
    assert gallery_zset_key("built", "top") != gallery_built_key("top")
    assert fake_valkey.zrevrange(gallery_zset_key("built", "top"), 0, -1) == [str(post.id).encode()]
    assert fake_valkey.get(gallery_built_key("top")) == NOW.isoformat().encode()


@pytest.mark.django_db
def test_rebuild_skips_when_lane_lock_is_held_and_releases_after_run(fake_valkey):
    art = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist")
    post = _make_post(author, art, apex_shards_count=10)

    # Simulate another worker currently rebuilding the same lane
    lock_key = gallery_lock_key("top")
    fake_valkey.set(lock_key, "other-worker-token", nx=True, ex=240)

    assert rebuild_gallery_sets("top", now=NOW) == 0
    assert fake_valkey.exists(gallery_zset_key("all", "top")) == 0
    assert fake_valkey.get(gallery_built_key("top")) is None
    # Skipped run must not delete the other worker's lock
    assert fake_valkey.get(lock_key) == b"other-worker-token"

    # Once the lock is gone, rebuild succeeds and releases its own lock
    fake_valkey.delete(lock_key)
    assert rebuild_gallery_sets("top", now=NOW) == 1
    assert fake_valkey.zrevrange(gallery_zset_key("all", "top"), 0, -1) == [str(post.id).encode()]
    assert fake_valkey.exists(lock_key) == 0


@pytest.mark.django_db
def test_rebuild_handles_valkey_pipeline_error_gracefully(monkeypatch):
    released: list[tuple] = []

    class FailingPipeline:
        def __getattr__(self, name):
            return lambda *a, **kw: self

        def execute(self):
            raise RuntimeError("Valkey down")

    class FailingClient:
        def set(self, key, value, nx=False, ex=None):
            return True

        def pipeline(self):
            return FailingPipeline()

        def eval(self, script, numkeys, *args):
            released.append(args)
            return 1

    monkeypatch.setattr(shard_store, "get_client", lambda: FailingClient())
    assert rebuild_gallery_sets("top", now=NOW) == 0
    assert len(released) == 1


@pytest.mark.django_db
def test_rebuild_handles_lock_acquisition_error_gracefully(monkeypatch):
    class FailingLockClient:
        def set(self, key, value, nx=False, ex=None):
            raise RuntimeError("Valkey unreachable")

    monkeypatch.setattr(shard_store, "get_client", lambda: FailingLockClient())
    assert rebuild_gallery_sets("trending", now=NOW) == 0


@pytest.mark.parametrize("bad_lane", ["hot", "weekly", ""])
def test_invalid_lane_raises_value_error(bad_lane):
    with pytest.raises(ValueError, match="Unknown gallery lane"):
        gallery_candidates(bad_lane, now=NOW)
    with pytest.raises(ValueError, match="Unknown gallery lane"):
        rebuild_gallery_sets(bad_lane, now=NOW)
    with pytest.raises(ValueError, match="Unknown gallery lane"):
        refresh_apex_gallery_scores_task(bad_lane)


# --- Task & Celery Beat schedule ----------------------------------------------------------


@pytest.mark.django_db
def test_refresh_apex_gallery_scores_task_runs_rebuild(fake_valkey):
    now = datetime.now(UTC)
    art = PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("artist", now=now)
    post = _make_post(author, art, created_at=now - timedelta(hours=1))

    assert refresh_apex_gallery_scores_task("trending") == 1
    assert fake_valkey.zrevrange(gallery_zset_key("all", "trending"), 0, -1) == [
        str(post.id).encode()
    ]


def test_celery_beat_has_apex_gallery_entries(settings):
    schedule = settings.CELERY_BEAT_SCHEDULE
    assert schedule["apex-gallery-trending"] == {
        "task": "apps.posts.tasks.refresh_apex_gallery_scores_task",
        "args": ("trending",),
        "schedule": 300,
    }
    assert schedule["apex-gallery-top"] == {
        "task": "apps.posts.tasks.refresh_apex_gallery_scores_task",
        "args": ("top",),
        "schedule": 1800,
    }
