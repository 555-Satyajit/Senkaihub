"""Tests for Hall of Fame computation, Beat tasks, and management command."""

from datetime import datetime, timedelta
from io import StringIO

import pytest
from celery.schedules import crontab
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Q

from apps.clans.tests.factories import make_clan
from apps.posts.apex_services import (
    build_hof_snapshot,
    compute_hall_of_fame,
    engagement_for_post,
    period_engagement,
    rank_hall_of_fame,
)
from apps.posts.models import HallOfFameEntry, Post, PostCategory, PostComment, SoulShard
from apps.posts.periods import period_bounds
from apps.posts.tasks import compute_hall_of_fame_task
from apps.users.selectors import profile_cache_key

User = get_user_model()

PERIOD_TYPE = "weekly"
PERIOD_KEY = "2026-W20"
PERIOD_START, PERIOD_END = period_bounds(PERIOD_TYPE, PERIOD_KEY)
AFTER_CLOSE = PERIOD_END + timedelta(hours=1)
MID_PERIOD = PERIOD_START + timedelta(days=2)


@pytest.fixture(autouse=True)
def _apex_default_settings(settings):
    """Pin default Apex thresholds so local .env overrides cannot break baseline tests."""
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 7
    settings.APEX_MIN_SHARDS_EARNED = 10
    settings.APEX_HOF_MIN_UNIQUE_SHARDERS = 5
    settings.APEX_HOF_TOP_N = 10


def _make_user(
    username: str,
    *,
    age_days: int = 30,
    shards_earned: int = 20,
    is_private: bool = False,
    is_active: bool = True,
    now: datetime = AFTER_CLOSE,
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


def _add_shards(post: Post, users: list, at: datetime = MID_PERIOD) -> None:
    created_ids = []
    for u in users:
        counts = u.pk != post.author_id
        shard = SoulShard.objects.create(post=post, user=u, counts_for_apex=counts)
        created_ids.append(shard.pk)
    SoulShard.objects.filter(pk__in=created_ids).update(created_at=at)


def _add_comments(
    post: Post,
    users: list,
    *,
    at: datetime = MID_PERIOD,
    is_deleted: bool = False,
) -> None:
    created_ids = []
    for i, u in enumerate(users):
        comment = PostComment.objects.create(
            post=post, author=u, content=f"c{i}", is_deleted=is_deleted
        )
        created_ids.append(comment.pk)
    PostComment.objects.filter(pk__in=created_ids).update(created_at=at)


@pytest.fixture
def voters(db):
    return [_make_user(f"voter_{i}") for i in range(12)]


@pytest.mark.django_db
def test_min_sharders_gate(voters):
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("author_gate")
    winner = Post.objects.create(author=author, category=cat, title="Six Shards")
    loser = Post.objects.create(author=author, category=cat, title="Four Shards Many Comments")

    _add_shards(winner, voters[:6])
    _add_shards(loser, voters[:4])
    _add_comments(loser, voters[:10])
    _add_comments(loser, voters[:10])

    written = compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE)
    assert written == 2  # 1 in "all", 1 in "art"
    entries = list(
        HallOfFameEntry.objects.filter(period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all")
    )
    assert [e.post_id for e in entries] == [winner.id]
    assert entries[0].shards == 6
    assert entries[0].comments == 0
    assert entries[0].score == 18.0


@pytest.mark.django_db
def test_period_bounds_half_open(voters):
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("author_bounds")
    post = Post.objects.create(author=author, category=cat, title="Bounds Post")

    # Before start: ignored
    _add_shards(post, [voters[0]], at=PERIOD_START - timedelta(seconds=1))
    # Exactly at start: counted
    _add_shards(post, [voters[1]], at=PERIOD_START)
    # Inside period: counted
    _add_shards(post, voters[2:6], at=MID_PERIOD)
    # Exactly at end: ignored
    _add_shards(post, [voters[6]], at=PERIOD_END)
    # After end: ignored
    _add_shards(post, [voters[7]], at=PERIOD_END + timedelta(seconds=1))

    _add_comments(post, [voters[0]], at=PERIOD_START - timedelta(seconds=1))
    _add_comments(post, [voters[1]], at=PERIOD_START)
    _add_comments(post, [voters[2]], at=PERIOD_END)

    assert engagement_for_post(post, PERIOD_TYPE, PERIOD_KEY) == (5, 1)
    assert period_engagement(PERIOD_TYPE, PERIOD_KEY)[post.id] == (5, 1)


@pytest.mark.django_db
def test_self_engagement_and_deleted_comments_ignored(voters):
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("author_self")
    post = Post.objects.create(author=author, category=cat, title="Self Check")

    # 4 external + 1 self = 4 non-self (below gate of 5)
    _add_shards(post, [*voters[:4], author])
    _add_comments(post, [author, voters[0]])
    _add_comments(post, [voters[1]], is_deleted=True)

    assert engagement_for_post(post, PERIOD_TYPE, PERIOD_KEY) == (4, 1)
    assert compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE) == 0


@pytest.mark.django_db
def test_ineligible_authors_excluded(voters):
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    good = _make_user("good_u", age_days=10, shards_earned=10)
    too_new = _make_user("new_u", age_days=3, shards_earned=50)
    low_shards = _make_user("low_u", age_days=30, shards_earned=9)
    private_u = _make_user("priv_u", age_days=30, shards_earned=50, is_private=True)
    inactive_u = _make_user("inact_u", age_days=30, shards_earned=50, is_active=False)

    good_post = None
    for u in [good, too_new, low_shards, private_u, inactive_u]:
        p = Post.objects.create(author=u, category=cat, title=f"Post by {u.username}")
        _add_shards(p, voters[:6])
        if u == good:
            good_post = p

    compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE)
    all_entries = list(
        HallOfFameEntry.objects.filter(period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all")
    )
    assert [e.post_id for e in all_entries] == [good_post.id]


@pytest.mark.django_db
def test_ranking_and_tie_breaks(voters):
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("tie_author")
    t_early = PERIOD_START + timedelta(hours=1)
    t_late = PERIOD_START + timedelta(hours=2)

    # p_top: score = 3*8 + 2*0 = 24
    p_top = Post.objects.create(author=author, category=cat, title="Top")
    # p_high_s: score = 3*7 + 2*0 = 21 (S=7, C=0)
    p_high_s = Post.objects.create(author=author, category=cat, title="High S")
    # p_low_s_early: score = 3*5 + 2*3 = 21 (S=5, C=3), created earlier
    p_low_s_early = Post.objects.create(author=author, category=cat, title="Low S Early")
    # p_low_s_late_1 & _2: score=21 (S=5, C=3), identical timestamp -> lower id wins
    p_low_s_late_1 = Post.objects.create(author=author, category=cat, title="Low S Late 1")
    p_low_s_late_2 = Post.objects.create(author=author, category=cat, title="Low S Late 2")

    Post.objects.filter(pk=p_low_s_early.pk).update(created_at=t_early)
    Post.objects.filter(pk__in=[p_low_s_late_1.pk, p_low_s_late_2.pk]).update(created_at=t_late)

    _add_shards(p_top, voters[:8])
    _add_shards(p_high_s, voters[:7])
    _add_shards(p_low_s_early, voters[:5])
    _add_comments(p_low_s_early, voters[:3])
    _add_shards(p_low_s_late_1, voters[:5])
    _add_comments(p_low_s_late_1, voters[:3])
    _add_shards(p_low_s_late_2, voters[:5])
    _add_comments(p_low_s_late_2, voters[:3])

    compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE)
    ordered_ids = list(
        HallOfFameEntry.objects.filter(period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all")
        .order_by("rank")
        .values_list("post_id", flat=True)
    )
    assert ordered_ids == [
        p_top.id,
        p_high_s.id,
        p_low_s_early.id,
        p_low_s_late_1.id,
        p_low_s_late_2.id,
    ]


@pytest.mark.django_db
def test_scopes_and_clan_posts(voters):
    art = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    memes = PostCategory.objects.create(
        name="Memes", slug="memes", is_active=True, is_gallery_eligible=False
    )
    inactive = PostCategory.objects.create(
        name="Archived", slug="archived", is_active=False, is_gallery_eligible=True
    )
    author = _make_user("scope_author")

    p_art = Post.objects.create(author=author, category=art, title="Art Piece")
    p_meme_clan = Post.objects.create(
        author=author, category=memes, title="Clan Meme", clan=make_clan()
    )
    p_inactive = Post.objects.create(author=author, category=inactive, title="Inactive Cat")

    _add_shards(p_art, voters[:6])
    _add_shards(p_meme_clan, voters[:7])
    _add_shards(p_inactive, voters[:8])

    compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE)

    all_ids = list(
        HallOfFameEntry.objects.filter(period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all")
        .order_by("rank")
        .values_list("post_id", flat=True)
    )
    art_ids = list(
        HallOfFameEntry.objects.filter(period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="art")
        .order_by("rank")
        .values_list("post_id", flat=True)
    )
    assert all_ids == [p_meme_clan.id, p_art.id]
    assert art_ids == [p_art.id]
    assert not HallOfFameEntry.objects.filter(scope__in=["memes", "archived"]).exists()


@pytest.mark.django_db
def test_idempotent_without_force(voters):
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("idem_author")
    p = Post.objects.create(author=author, category=cat, title="First")
    _add_shards(p, voters[:6])

    first = compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE)
    second = compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE)
    assert first == 2
    assert second == 0


@pytest.mark.django_db
def test_force_preserves_manual_entries_and_ranks(voters):
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("force_author")
    p1 = Post.objects.create(author=author, category=cat, title="P1")
    p2 = Post.objects.create(author=author, category=cat, title="P2")
    p3 = Post.objects.create(author=author, category=cat, title="P3")

    _add_shards(p1, voters[:9])
    _add_shards(p2, voters[:7])
    _add_shards(p3, voters[:6])

    # Manually pin p2 at rank 2 and p1 at rank 5 before forced recompute
    HallOfFameEntry.objects.create(
        period_type=PERIOD_TYPE,
        period_key=PERIOD_KEY,
        scope="all",
        rank=2,
        post=p2,
        author=author,
        score=21.0,
        shards=7,
        comments=0,
        snapshot=build_hof_snapshot(p2),
        is_manual=True,
    )
    HallOfFameEntry.objects.create(
        period_type=PERIOD_TYPE,
        period_key=PERIOD_KEY,
        scope="all",
        rank=5,
        post=p1,
        author=author,
        score=27.0,
        shards=9,
        comments=0,
        snapshot=build_hof_snapshot(p1),
        is_manual=True,
    )

    compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, force=True, now=AFTER_CLOSE)

    entries = list(
        HallOfFameEntry.objects.filter(
            period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all"
        ).order_by("rank")
    )
    # Rank 1 gets p3 (the only non-manual winner); ranks 2 & 5 stay manual with p2 & p1.
    assert [(e.rank, e.post_id, e.is_manual) for e in entries] == [
        (1, p3.id, False),
        (2, p2.id, True),
        (5, p1.id, True),
    ]


@pytest.mark.django_db
def test_open_period_raises_unless_allow_open(voters):
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("open_author")
    p = Post.objects.create(author=author, category=cat, title="Open Period Post")
    _add_shards(p, voters[:6])

    with pytest.raises(ValueError, match="not closed yet"):
        compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=MID_PERIOD)

    written = compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, allow_open=True, now=MID_PERIOD)
    assert written == 2


@pytest.mark.django_db
def test_quiet_period_writes_only_qualifying_rows(voters):
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("quiet_author")
    p1 = Post.objects.create(author=author, category=cat, title="Quiet 1")
    p2 = Post.objects.create(author=author, category=cat, title="Quiet 2")
    _add_shards(p1, voters[:6])
    _add_shards(p2, voters[:5])

    compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE)
    assert (
        HallOfFameEntry.objects.filter(
            period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all"
        ).count()
        == 2
    )


@pytest.mark.django_db(transaction=True)
def test_cache_invalidation_after_commit(voters):
    cache.clear()
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("cache_author")
    p = Post.objects.create(author=author, category=cat, title="Cached Winner")
    _add_shards(p, voters[:6])

    hof_all_key = f"apex:hof:{PERIOD_TYPE}:{PERIOD_KEY}:all"
    hof_art_key = f"apex:hof:{PERIOD_TYPE}:{PERIOD_KEY}:art"
    periods_all_key = f"apex:hof:periods:{PERIOD_TYPE}:all"
    periods_art_key = f"apex:hof:periods:{PERIOD_TYPE}:art"
    prof_key = profile_cache_key(author.username)

    for key in [hof_all_key, hof_art_key, periods_all_key, periods_art_key, prof_key]:
        cache.set(key, "stale", timeout=300)

    compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE)

    for key in [hof_all_key, hof_art_key, periods_all_key, periods_art_key, prof_key]:
        assert cache.get(key) is None


@pytest.mark.django_db
def test_beat_schedule_entries_and_task(settings, monkeypatch, voters):
    schedule = settings.CELERY_BEAT_SCHEDULE
    assert schedule["apex-hof-weekly"] == {
        "task": "apps.posts.tasks.compute_hall_of_fame_task",
        "args": ("weekly",),
        "schedule": crontab(minute=15, hour=0, day_of_week="mon"),
    }
    assert schedule["apex-hof-monthly"] == {
        "task": "apps.posts.tasks.compute_hall_of_fame_task",
        "args": ("monthly",),
        "schedule": crontab(minute=20, hour=0, day_of_month="1"),
    }
    assert schedule["apex-hof-yearly"] == {
        "task": "apps.posts.tasks.compute_hall_of_fame_task",
        "args": ("yearly",),
        "schedule": crontab(minute=30, hour=0, day_of_month="1", month_of_year="1"),
    }

    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("task_author")
    p = Post.objects.create(author=author, category=cat, title="Task Winner")
    _add_shards(p, voters[:6])

    monkeypatch.setattr("apps.posts.apex_services.timezone.now", lambda: AFTER_CLOSE)
    written = compute_hall_of_fame_task("weekly")
    assert written == 2


@pytest.mark.django_db
def test_management_command(voters):
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("cmd_author")
    p = Post.objects.create(author=author, category=cat, title="Cmd Winner")
    _add_shards(p, voters[:6])

    out = StringIO()
    call_command(
        "compute_hall_of_fame",
        "--period-type",
        PERIOD_TYPE,
        "--period-key",
        PERIOD_KEY,
        "--allow-open",
        stdout=out,
    )
    output = out.getvalue()
    assert "all: 1" in output
    assert "art: 1" in output
    assert "Total written: 2" in output

    # Future period without --allow-open raises CommandError
    with pytest.raises(CommandError, match="not closed yet"):
        call_command(
            "compute_hall_of_fame",
            "--period-type",
            "yearly",
            "--period-key",
            "2099",
        )


@pytest.mark.django_db
def test_query_budget_max_4_queries(django_assert_max_num_queries, voters):
    art = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    cos = PostCategory.objects.create(
        name="Cosplay", slug="cosplay", is_active=True, is_gallery_eligible=True
    )
    authors = [_make_user(f"qb_author_{i}") for i in range(4)]
    for i, author in enumerate(authors):
        cat = art if i % 2 == 0 else cos
        post = Post.objects.create(author=author, category=cat, title=f"QB Post {i}")
        _add_shards(post, voters[: 5 + i])
        _add_comments(post, voters[:2])

    with django_assert_max_num_queries(4):
        ranked = rank_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE)

    assert len(ranked["all"]) == 4
    assert len(ranked["art"]) == 2
    assert len(ranked["cosplay"]) == 2


def test_untrusted_shards_count_neither_for_score_nor_for_the_sharder_gate(voters):
    author = _make_user("gated_author")
    category = PostCategory.objects.create(name="Gated", slug="gated", is_gallery_eligible=True)
    ranked = Post.objects.create(author=author, category=category, title="Five trusted")
    short = Post.objects.create(author=author, category=category, title="Four trusted")
    _add_shards(ranked, voters[:7])
    _add_shards(short, voters[:7])
    untrusted = Q(post=ranked, user__in=voters[5:7]) | Q(post=short, user__in=voters[4:7])
    SoulShard.objects.filter(untrusted).update(counts_for_apex=False)

    compute_hall_of_fame(PERIOD_TYPE, PERIOD_KEY, now=AFTER_CLOSE)

    entry = HallOfFameEntry.objects.get(scope="all")
    assert (entry.post, entry.shards, entry.score) == (ranked, 5, 15)
    assert engagement_for_post(ranked, PERIOD_TYPE, PERIOD_KEY) == (5, 0)
