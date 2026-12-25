"""Tests for Hall of Fame Django Admin curation and recompute actions/view."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.posts.apex_services import build_hof_snapshot
from apps.posts.models import HallOfFameEntry, Post, PostCategory, PostComment, SoulShard
from apps.posts.periods import period_bounds, period_key_for
from apps.users.selectors import profile_cache_key

User = get_user_model()

PERIOD_TYPE = "weekly"
PERIOD_KEY = "2026-W20"
PERIOD_START, PERIOD_END = period_bounds(PERIOD_TYPE, PERIOD_KEY)
MID_PERIOD = PERIOD_START + timedelta(days=2)


@pytest.fixture(autouse=True)
def _apex_default_settings(settings):
    """Pin default Apex thresholds so local .env overrides cannot break baseline tests."""
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 7
    settings.APEX_MIN_SHARDS_EARNED = 10
    settings.APEX_HOF_MIN_UNIQUE_SHARDERS = 5
    settings.APEX_HOF_TOP_N = 10


def _make_user(username: str, *, is_staff: bool = False, is_superuser: bool = False):
    now = timezone.now()
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="pw",
        is_staff=is_staff,
        is_superuser=is_superuser,
        date_joined=now - timedelta(days=30),
        shards_earned=50,
    )


def _add_shards(post: Post, users: list, at=MID_PERIOD) -> None:
    ids = [SoulShard.objects.create(post=post, user=u, counts_for_apex=True).pk for u in users]
    SoulShard.objects.filter(pk__in=ids).update(created_at=at)


def _add_comments(post: Post, users: list, at=MID_PERIOD) -> None:
    ids = [PostComment.objects.create(post=post, author=u, content="nice").pk for u in users]
    PostComment.objects.filter(pk__in=ids).update(created_at=at)


@pytest.fixture
def admin_client(db):
    superuser = _make_user("hof_super", is_staff=True, is_superuser=True)
    client = Client()
    client.force_login(superuser)
    return client, superuser


@pytest.mark.django_db(transaction=True)
def test_manual_add_sets_metadata_snapshot_engagement_and_clears_cache(admin_client):
    cache.clear()
    client, superuser = admin_client
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("curated_author")
    voters = [_make_user(f"v_{i}") for i in range(4)]
    post = Post.objects.create(author=author, category=cat, title="Curated Piece")
    _add_shards(post, voters[:3])
    _add_comments(post, voters[:2])

    hof_key = f"apex:hof:{PERIOD_TYPE}:{PERIOD_KEY}:all"
    periods_key = f"apex:hof:periods:{PERIOD_TYPE}:all"
    prof_key = profile_cache_key(author.username)
    for key in (hof_key, periods_key, prof_key):
        cache.set(key, "stale", timeout=300)

    res = client.post(
        reverse("admin:posts_halloffameentry_add"),
        data={
            "period_type": PERIOD_TYPE,
            "period_key": PERIOD_KEY,
            "scope": "all",
            "rank": "1",
            "post": str(post.pk),
        },
    )
    assert res.status_code == 302

    entry = HallOfFameEntry.objects.get(
        period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all", rank=1
    )
    assert entry.is_manual is True
    assert entry.curated_by == superuser
    assert entry.author == author
    assert entry.snapshot == build_hof_snapshot(post)
    assert entry.shards == 3
    assert entry.comments == 2
    assert entry.score == 13.0

    for key in (hof_key, periods_key, prof_key):
        assert cache.get(key) is None


@pytest.mark.django_db
def test_duplicate_slot_and_duplicate_post_show_form_errors(admin_client):
    client, _ = admin_client
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("dup_author")
    p1 = Post.objects.create(author=author, category=cat, title="Post 1")
    p2 = Post.objects.create(author=author, category=cat, title="Post 2")

    HallOfFameEntry.objects.create(
        period_type=PERIOD_TYPE,
        period_key=PERIOD_KEY,
        scope="all",
        rank=1,
        post=p1,
        author=author,
        score=10.0,
        snapshot=build_hof_snapshot(p1),
        is_manual=True,
    )

    add_url = reverse("admin:posts_halloffameentry_add")

    # Duplicate slot (rank 1 already taken) -> 200 form error, not 500
    res_slot = client.post(
        add_url,
        data={
            "period_type": PERIOD_TYPE,
            "period_key": PERIOD_KEY,
            "scope": "all",
            "rank": "1",
            "post": str(p2.pk),
        },
    )
    assert res_slot.status_code == 200
    assert "rank" in res_slot.context["adminform"].form.errors

    # Duplicate post in same period & scope -> 200 form error, not 500
    res_post = client.post(
        add_url,
        data={
            "period_type": PERIOD_TYPE,
            "period_key": PERIOD_KEY,
            "scope": "all",
            "rank": "2",
            "post": str(p1.pk),
        },
    )
    assert res_post.status_code == 200
    assert "post" in res_post.context["adminform"].form.errors

    # Invalid period_key, scope, and rank -> 200 form errors
    res_invalid = client.post(
        add_url,
        data={
            "period_type": PERIOD_TYPE,
            "period_key": "2026-99",
            "scope": "nonexistent-slug",
            "rank": "11",
            "post": str(p2.pk),
        },
    )
    assert res_invalid.status_code == 200
    errors = res_invalid.context["adminform"].form.errors
    assert "period_key" in errors
    assert "scope" in errors
    assert "rank" in errors


@pytest.mark.django_db
def test_recompute_action_keeps_manual_entry_and_handles_open_period(admin_client):
    client, _ = admin_client
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("action_author")
    voters = [_make_user(f"av_{i}") for i in range(7)]

    p_manual = Post.objects.create(author=author, category=cat, title="Manual Pin")
    p_winner = Post.objects.create(author=author, category=cat, title="Computed Winner")
    _add_shards(p_winner, voters[:6])

    manual_entry = HallOfFameEntry.objects.create(
        period_type=PERIOD_TYPE,
        period_key=PERIOD_KEY,
        scope="all",
        rank=2,
        post=p_manual,
        author=author,
        score=0.0,
        snapshot=build_hof_snapshot(p_manual),
        is_manual=True,
    )

    open_key = period_key_for("weekly", timezone.now())
    open_entry = HallOfFameEntry.objects.create(
        period_type="weekly",
        period_key=open_key,
        scope="all",
        rank=1,
        post=p_manual,
        author=author,
        score=0.0,
        snapshot=build_hof_snapshot(p_manual),
        is_manual=True,
    )

    changelist_url = reverse("admin:posts_halloffameentry_changelist")
    res = client.post(
        changelist_url,
        data={
            "action": "recompute_selected_periods",
            "_selected_action": [str(manual_entry.pk), str(open_entry.pk)],
        },
        follow=True,
    )
    assert res.status_code == 200
    msgs = [m.message for m in res.context["messages"]]
    assert any(f"Recomputed {PERIOD_TYPE} {PERIOD_KEY}" in m for m in msgs)
    assert any("not closed yet" in m for m in msgs)

    # Closed period kept manual entry at rank 2 and filled rank 1 with p_winner
    all_entries = list(
        HallOfFameEntry.objects.filter(
            period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all"
        ).order_by("rank")
    )
    assert [(e.rank, e.post_id, e.is_manual) for e in all_entries] == [
        (1, p_winner.id, False),
        (2, p_manual.id, True),
    ]


@pytest.mark.django_db
def test_recompute_view_closed_and_open_periods(admin_client):
    client, _ = admin_client
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("view_author")
    voters = [_make_user(f"vv_{i}") for i in range(6)]
    p_manual = Post.objects.create(author=author, category=cat, title="Manual Stay")
    p_winner = Post.objects.create(author=author, category=cat, title="View Winner")
    _add_shards(p_winner, voters[:6])

    HallOfFameEntry.objects.create(
        period_type=PERIOD_TYPE,
        period_key=PERIOD_KEY,
        scope="all",
        rank=3,
        post=p_manual,
        author=author,
        score=0.0,
        snapshot=build_hof_snapshot(p_manual),
        is_manual=True,
    )

    recompute_url = reverse("admin:posts_halloffameentry_recompute")
    assert client.get(recompute_url).status_code == 200

    # Open period without allow_open shows error and writes nothing
    open_key = period_key_for("weekly", timezone.now())
    res_open = client.post(
        recompute_url,
        data={"period_type": "weekly", "period_key": open_key},
    )
    assert res_open.status_code == 200
    assert not HallOfFameEntry.objects.filter(period_type="weekly", period_key=open_key).exists()
    assert any("not closed yet" in m.message for m in res_open.context["messages"])

    # Closed period recomputes, keeps manual row at rank 3, redirects to filtered changelist
    res_closed = client.post(
        recompute_url,
        data={"period_type": PERIOD_TYPE, "period_key": PERIOD_KEY},
    )
    assert res_closed.status_code == 302
    assert PERIOD_KEY in res_closed["Location"]
    entries = list(
        HallOfFameEntry.objects.filter(
            period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all"
        ).order_by("rank")
    )
    assert [(e.rank, e.post_id, e.is_manual) for e in entries] == [
        (1, p_winner.id, False),
        (3, p_manual.id, True),
    ]


@pytest.mark.django_db(transaction=True)
def test_delete_model_and_delete_queryset_clear_cache(admin_client):
    cache.clear()
    client, _ = admin_client
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("del_author")
    p1 = Post.objects.create(author=author, category=cat, title="Del 1")
    p2 = Post.objects.create(author=author, category=cat, title="Del 2")

    e1 = HallOfFameEntry.objects.create(
        period_type=PERIOD_TYPE,
        period_key=PERIOD_KEY,
        scope="all",
        rank=1,
        post=p1,
        author=author,
        score=20.0,
        snapshot=build_hof_snapshot(p1),
        is_manual=True,
    )
    e2 = HallOfFameEntry.objects.create(
        period_type=PERIOD_TYPE,
        period_key=PERIOD_KEY,
        scope="art",
        rank=1,
        post=p2,
        author=author,
        score=20.0,
        snapshot=build_hof_snapshot(p2),
        is_manual=True,
    )

    # Single delete_model
    hof_all = f"apex:hof:{PERIOD_TYPE}:{PERIOD_KEY}:all"
    prof_key = profile_cache_key(author.username)
    cache.set(hof_all, "stale", timeout=300)
    cache.set(prof_key, "stale", timeout=300)

    res1 = client.post(
        reverse("admin:posts_halloffameentry_delete", args=[e1.pk]),
        data={"post": "yes"},
    )
    assert res1.status_code == 302
    assert cache.get(hof_all) is None
    assert cache.get(prof_key) is None

    # Bulk delete_queryset via changelist action
    hof_art = f"apex:hof:{PERIOD_TYPE}:{PERIOD_KEY}:art"
    periods_art = f"apex:hof:periods:{PERIOD_TYPE}:art"
    cache.set(hof_art, "stale", timeout=300)
    cache.set(periods_art, "stale", timeout=300)
    cache.set(prof_key, "stale", timeout=300)

    res2 = client.post(
        reverse("admin:posts_halloffameentry_changelist"),
        data={
            "action": "delete_selected",
            "_selected_action": [str(e2.pk)],
            "post": "yes",
        },
    )
    assert res2.status_code == 302
    assert cache.get(hof_art) is None
    assert cache.get(periods_art) is None
    assert cache.get(prof_key) is None


@pytest.mark.django_db
def test_recompute_view_requires_change_permission():
    staff_no_perm = _make_user("staff_no_perm", is_staff=True)
    staff_with_perm = _make_user("staff_with_perm", is_staff=True)
    ct = ContentType.objects.get_for_model(HallOfFameEntry)
    change_perm = Permission.objects.get(content_type=ct, codename="change_halloffameentry")
    staff_with_perm.user_permissions.add(change_perm)

    recompute_url = reverse("admin:posts_halloffameentry_recompute")

    c1 = Client()
    c1.force_login(staff_no_perm)
    assert c1.get(recompute_url).status_code == 403
    assert (
        c1.post(
            recompute_url,
            data={"period_type": PERIOD_TYPE, "period_key": PERIOD_KEY},
        ).status_code
        == 403
    )

    c2 = Client()
    c2.force_login(staff_with_perm)
    assert c2.get(recompute_url).status_code == 200


@pytest.mark.django_db
def test_recompute_action_requires_change_permission():
    cat = PostCategory.objects.create(
        name="Art", slug="art", is_active=True, is_gallery_eligible=True
    )
    author = _make_user("act_perm_author")
    voters = [_make_user(f"apv_{i}") for i in range(6)]
    p_manual = Post.objects.create(author=author, category=cat, title="Manual Pin")
    p_winner = Post.objects.create(author=author, category=cat, title="Computed Winner")
    _add_shards(p_winner, voters[:6])

    entry = HallOfFameEntry.objects.create(
        period_type=PERIOD_TYPE,
        period_key=PERIOD_KEY,
        scope="all",
        rank=2,
        post=p_manual,
        author=author,
        score=0.0,
        snapshot=build_hof_snapshot(p_manual),
        is_manual=True,
    )

    ct = ContentType.objects.get_for_model(HallOfFameEntry)
    view_perm = Permission.objects.get(content_type=ct, codename="view_halloffameentry")
    change_perm = Permission.objects.get(content_type=ct, codename="change_halloffameentry")

    view_only_staff = _make_user("staff_view_only", is_staff=True)
    view_only_staff.user_permissions.add(view_perm)

    change_staff = _make_user("staff_can_change", is_staff=True)
    change_staff.user_permissions.add(view_perm, change_perm)

    changelist_url = reverse("admin:posts_halloffameentry_changelist")

    # View-only staff cannot execute recompute_selected_periods
    c_view = Client()
    c_view.force_login(view_only_staff)
    c_view.post(
        changelist_url,
        data={
            "action": "recompute_selected_periods",
            "_selected_action": [str(entry.pk)],
        },
        follow=True,
    )
    assert (
        HallOfFameEntry.objects.filter(
            period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all"
        ).count()
        == 1
    )

    # Change-permitted staff can execute recompute_selected_periods
    c_change = Client()
    c_change.force_login(change_staff)
    res = c_change.post(
        changelist_url,
        data={
            "action": "recompute_selected_periods",
            "_selected_action": [str(entry.pk)],
        },
        follow=True,
    )
    assert res.status_code == 200
    assert (
        HallOfFameEntry.objects.filter(
            period_type=PERIOD_TYPE, period_key=PERIOD_KEY, scope="all"
        ).count()
        == 2
    )
