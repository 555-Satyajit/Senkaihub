"""The Hall of Fame review window: provisional entries, publishing, revoking, and recompute."""

from datetime import timedelta

import pytest
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.moderation.strike_services import issue_strike, revoke_strike
from apps.posts import apex_hof_review
from apps.posts.apex_champions import champion_summaries_for_posts, champion_summaries_for_users
from apps.posts.apex_hof_review import publish_provisional_hof, revoke_hof_entry
from apps.posts.apex_services import compute_hall_of_fame, save_manual_hof_entry
from apps.posts.models import HallOfFameEntry, Post, PostCategory, SoulShard
from apps.posts.periods import period_bounds
from apps.posts.services import delete_post, exclude_post, hold_post, release_post
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

PERIOD = ("weekly", "2026-W20")
START, END = period_bounds(*PERIOD)
COMPUTED = END + timedelta(minutes=15)
DUE = COMPUTED + timedelta(hours=24)
URL = f"/api/posts/apex/hall-of-fame?period_key={PERIOD[1]}"
Status = HallOfFameEntry.Status

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _apex_settings(settings):
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = 7
    settings.APEX_MIN_SHARDS_EARNED = 0
    settings.APEX_HOF_MIN_UNIQUE_SHARDERS = 1
    settings.APEX_HOF_TOP_N = 10
    settings.APEX_HOF_REVIEW_HOURS = 24


@pytest.fixture
def admin_user():
    return UserFactory(username="reviewer", is_staff=True, is_superuser=True)


@pytest.fixture
def posts():
    """Twelve candidates, best first; only the "all" scope has entries."""
    category = PostCategory.objects.create(name="Art", slug="art", is_active=True)
    joined = START - timedelta(days=30)
    voters = [UserFactory(date_joined=joined) for _ in range(12)]
    created = []
    for index in range(12):
        author = UserFactory(date_joined=joined)
        post = Post.objects.create(author=author, category=category, title=f"P{index}")
        SoulShard.objects.bulk_create(
            SoulShard(post=post, user=voter, counts_for_apex=True) for voter in voters[index:]
        )
        created.append(post)
    SoulShard.objects.update(created_at=START + timedelta(days=1))
    return created


def compute(**kwargs):
    written = compute_hall_of_fame(*PERIOD, now=COMPUTED, **kwargs)
    HallOfFameEntry.objects.filter(status=Status.PROVISIONAL).update(awarded_at=COMPUTED)
    return written


def placed(*statuses):
    """{rank: post title} of the live entries (or only those with `statuses`)."""
    statuses = statuses or (Status.PROVISIONAL, Status.PUBLISHED)
    rows = HallOfFameEntry.objects.filter(status__in=statuses)
    return dict(rows.values_list("rank", "snapshot__title"))


def entry_at(rank):
    return HallOfFameEntry.objects.exclude(status=Status.REVOKED).get(rank=rank)


def titles(*numbers):
    return {rank: f"P{number}" for rank, number in enumerate(numbers, start=1)}


def test_provisional_entries_are_invisible_everywhere(client, posts):
    assert compute() == 10
    assert placed(Status.PROVISIONAL) == titles(*range(10))
    assert client.get(URL).json()["entries"] == []
    assert client.get("/api/posts/apex/hall-of-fame/periods").json()["items"] == []
    assert champion_summaries_for_posts([posts[0].id]) == {}
    assert champion_summaries_for_users([posts[0].author_id]) == {}


def test_publishes_after_the_window_and_not_before(client, posts):
    compute()
    assert publish_provisional_hof(now=DUE - timedelta(seconds=1)) == 0
    assert publish_provisional_hof(now=DUE) == 10
    assert publish_provisional_hof(now=DUE) == 0
    assert entry_at(1).published_at == DUE
    assert [e["rank"] for e in client.get(URL).json()["entries"]] == list(range(1, 11))
    periods = client.get("/api/posts/apex/hall-of-fame/periods").json()["items"]
    assert periods == [{"period_key": PERIOD[1], "entry_count": 10}]
    assert champion_summaries_for_posts([posts[0].id])[posts[0].id]["best_rank"] == 1
    assert posts[0].author_id in champion_summaries_for_users([posts[0].author_id])


def test_revoking_rank_3_moves_the_rest_up_and_refills_rank_10(posts, admin_user):
    compute()
    revoked = revoke_hof_entry(entry_at(3), by=admin_user, reason=" traced ")
    assert revoked.revoked_reason == "admin reviewer: traced"
    assert placed(Status.PROVISIONAL) == titles(0, 1, 3, 4, 5, 6, 7, 8, 9, 10)
    assert placed(Status.REVOKED) == {3: "P2"}


def test_revoking_without_another_candidate_leaves_the_last_rank_empty(posts, admin_user):
    for post in posts[10:]:
        post.delete()
    compute()
    revoke_hof_entry(entry_at(3), by=admin_user, reason="x")
    assert placed() == titles(0, 1, 3, 4, 5, 6, 7, 8, 9)


def test_the_replacement_gets_its_own_review_window(posts, admin_user):
    compute()
    revoke_hof_entry(entry_at(1), by=admin_user, reason="x")
    HallOfFameEntry.objects.filter(rank=10).update(awarded_at=DUE - timedelta(hours=1))
    assert publish_provisional_hof(now=DUE) == 9
    assert placed(Status.PROVISIONAL) == {10: "P10"}


def test_revoke_steps_over_manual_entries(posts, admin_user):
    compute()
    entry = entry_at(4)
    save_manual_hof_entry(entry, curated_by=admin_user)
    assert entry.status == Status.PUBLISHED
    assert entry.published_at is not None
    revoke_hof_entry(entry_at(2), by=admin_user, reason="x")
    assert placed() == titles(0, 2, 4, 3, 5, 6, 7, 8, 9, 10)


def test_published_ranks_never_move(posts, admin_user):
    compute()
    publish_provisional_hof(now=DUE)
    revoke_hof_entry(entry_at(3), by=admin_user, reason="x")
    expected = titles(*range(10))
    del expected[3]
    assert placed() == expected
    assert compute(force=True) == 0
    assert placed() == expected


def test_revoke_errors(posts, admin_user):
    compute()
    entry = entry_at(1)
    with pytest.raises(RuleViolation) as exc:
        revoke_hof_entry(entry, by=admin_user, reason="  ")
    assert exc.value.code == "reason_required"
    revoke_hof_entry(entry, by=admin_user, reason="x")
    with pytest.raises(RuleViolation) as exc:
        revoke_hof_entry(entry, by=admin_user, reason="x")
    assert exc.value.code == "already_revoked"
    HallOfFameEntry.objects.filter(pk=entry.pk).delete()
    with pytest.raises(RuleViolation) as exc:
        revoke_hof_entry(entry, by=admin_user, reason="x")
    assert exc.value.code == "not_found"


def test_held_posts_wait_and_excluded_or_deleted_ones_are_replaced(posts):
    compute()
    hold_post(posts[0], "check")
    exclude_post(posts[1], "stolen")
    delete_post(posts[2].author, posts[2].public_id)
    assert publish_provisional_hof(now=DUE) == 7
    # P0 is still in review at rank 1; P3 to P9 moved up two ranks and are public.
    assert placed(Status.PUBLISHED) == {rank: f"P{rank + 1}" for rank in range(2, 9)}
    assert placed(Status.PROVISIONAL) == {1: "P0", 9: "P10", 10: "P11"}
    reasons = HallOfFameEntry.objects.filter(status=Status.REVOKED).order_by("pk")
    assert [e.revoked_reason for e in reasons] == [
        "system: post excluded from The Apex",
        "system: post deleted during review",
    ]
    release_post(posts[0])
    publish_provisional_hof(now=DUE)
    assert placed(Status.PUBLISHED)[1] == "P0"


def test_excluded_posts_are_revoked_before_the_window_ends(posts):
    compute()
    exclude_post(posts[0], "stolen")
    assert publish_provisional_hof(now=COMPUTED + timedelta(hours=1)) == 0
    assert placed() == titles(*range(1, 11))


@pytest.mark.parametrize("scheduled_compute", [True, False])
def test_entries_computed_early_are_rebuilt_and_reviewed_after_the_close(posts, scheduled_compute):
    early = START + timedelta(days=2)
    assert compute_hall_of_fame(*PERIOD, allow_open=True, now=early) == 10
    HallOfFameEntry.objects.update(awarded_at=early)
    # Still open: not published, and computing again changes nothing.
    assert publish_provisional_hof(now=END - timedelta(seconds=1)) == 0
    assert compute_hall_of_fame(*PERIOD, allow_open=True, now=early) == 0

    # P0 loses its lead before the period ends.
    SoulShard.objects.filter(post=posts[0]).delete()
    if scheduled_compute:
        assert compute() == 10
    else:  # the publish task finds the old entries first
        assert publish_provisional_hof(now=COMPUTED) == 0
        HallOfFameEntry.objects.update(awarded_at=COMPUTED)
    assert placed(Status.PROVISIONAL) == titles(*range(1, 11))
    assert publish_provisional_hof(now=DUE - timedelta(seconds=1)) == 0
    assert publish_provisional_hof(now=DUE) == 10


def test_one_failing_scope_does_not_stop_the_others(posts, monkeypatch):
    PostCategory.objects.update(is_gallery_eligible=True)
    compute()
    review = apex_hof_review._review_scope

    def flaky(period_type, period_key, scope, now):
        if scope == "all":
            raise RuntimeError("boom")
        return review(period_type, period_key, scope, now)

    monkeypatch.setattr(apex_hof_review, "_review_scope", flaky)
    assert publish_provisional_hof(now=DUE) == 10
    assert set(
        HallOfFameEntry.objects.filter(status=Status.PUBLISHED).values_list("scope", flat=True)
    ) == {"art"}


def test_recompute_without_force_is_idempotent(posts, admin_user):
    compute()
    before = list(HallOfFameEntry.objects.values_list("pk", "rank"))
    assert compute() == 0
    assert list(HallOfFameEntry.objects.values_list("pk", "rank")) == before


def test_force_never_brings_back_a_revoked_post(posts, admin_user):
    compute()
    revoke_hof_entry(entry_at(1), by=admin_user, reason="x")
    assert compute(force=True) == 10
    assert placed(Status.PROVISIONAL) == titles(*range(1, 11))
    assert placed(Status.REVOKED) == {1: "P0"}


def test_force_keeps_published_winners_and_rebuilds_below_them(posts):
    compute()
    hold_post(posts[1], "check")
    HallOfFameEntry.objects.filter(rank__gt=5).update(awarded_at=DUE)
    publish_provisional_hof(now=DUE)
    kept = set(HallOfFameEntry.objects.filter(rank__lte=5).values_list("pk", "rank", "status"))
    Post.objects.filter(pk=posts[6].pk).update(apex_status=Post.ApexStatus.EXCLUDED)
    assert compute(force=True) == 5
    assert (
        set(HallOfFameEntry.objects.filter(rank__lte=5).values_list("pk", "rank", "status")) == kept
    )
    assert placed() == titles(0, 1, 2, 3, 4, 5, 7, 8, 9, 10)


def test_revoked_rows_free_their_slot_but_live_ones_stay_unique(posts, admin_user):
    compute()
    revoked = revoke_hof_entry(entry_at(1), by=admin_user, reason="x")
    save_manual_hof_entry(
        HallOfFameEntry(
            period_type=PERIOD[0], period_key=PERIOD[1], scope="art", rank=1, post=posts[0]
        ),
        curated_by=admin_user,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        HallOfFameEntry.objects.filter(pk=revoked.pk).update(status=Status.PUBLISHED)


def test_a_revoked_entry_cannot_be_saved_as_manual(posts, admin_user):
    compute()
    revoked = revoke_hof_entry(entry_at(1), by=admin_user, reason="x")
    with pytest.raises(RuleViolation) as exc:
        save_manual_hof_entry(revoked, curated_by=admin_user)
    assert exc.value.code == "entry_revoked"


@pytest.mark.django_db(transaction=True)
def test_publishing_and_revoking_clear_the_cached_response(client, posts, admin_user):
    cache.clear()
    compute()
    HallOfFameEntry.objects.filter(rank=10).update(awarded_at=DUE)
    publish_provisional_hof(now=DUE)
    assert len(client.get(URL).json()["entries"]) == 9
    publish_provisional_hof(now=DUE + timedelta(hours=24))
    assert len(client.get(URL).json()["entries"]) == 10
    revoke_hof_entry(entry_at(2), by=admin_user, reason="x")
    assert [e["rank"] for e in client.get(URL).json()["entries"]] == [1, *range(3, 11)]


def test_admin_revoke_action(client, posts, admin_user):
    compute()
    client.force_login(admin_user)
    url = reverse("admin:posts_halloffameentry_changelist")
    entry = entry_at(3)
    data = {"action": "revoke_selected_entries", "_selected_action": [entry.pk]}
    page = client.post(url, data, follow=True)
    assert "Give a reason to revoke." in page.content.decode()
    assert placed(Status.REVOKED) == {}
    page = client.post(url, {**data, "reason": "traced"}, follow=True)
    assert "Revoked 1 entries." in page.content.decode()
    assert placed(Status.REVOKED) == {3: "P2"}
    page = client.post(url, {**data, "reason": "traced"}, follow=True)
    assert "already revoked" in page.content.decode()
    # The revoked entry can be read but not saved.
    change = reverse("admin:posts_halloffameentry_change", args=[entry.pk])
    assert client.get(change).status_code == 200
    assert client.post(change, {"rank": 1}).status_code == 403


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"apex_banned_until": DUE + timedelta(days=1)}, "author banned from The Apex"),
        ({"is_active": False}, "author's account is deactivated"),
    ],
)
def test_entries_of_banned_or_inactive_authors_are_replaced(posts, change, reason):
    compute()
    authors = type(posts[0].author).objects.filter(pk=posts[0].author_id)
    authors.update(**change)
    # It may still be undone, so nothing happens before the window ends.
    assert publish_provisional_hof(now=DUE - timedelta(seconds=1)) == 0
    assert placed(Status.PROVISIONAL)[1] == "P0"
    assert publish_provisional_hof(now=DUE) == 9
    assert placed(Status.PUBLISHED) == titles(*range(1, 10))
    revoked = HallOfFameEntry.objects.get(status=Status.REVOKED)
    assert revoked.revoked_reason == f"system: {reason}"
    assert posts[0].id not in HallOfFameEntry.objects.filter(status=Status.PROVISIONAL).values_list(
        "post_id", flat=True
    )


def test_a_ban_lifted_during_the_review_costs_nothing(posts, admin_user):
    compute()
    strike = issue_strike(posts[0].author, "stolen_art", by=admin_user)
    publish_provisional_hof(now=COMPUTED + timedelta(hours=1))
    revoke_strike(strike, admin_user)
    assert publish_provisional_hof(now=DUE) == 10
    assert placed(Status.PUBLISHED) == titles(*range(10))


def test_a_recompute_reconsiders_posts_revoked_over_a_lifted_ban(posts):
    compute()
    # Rank 1 is due and its author is banned; the others are still in review.
    HallOfFameEntry.objects.filter(rank__gt=1).update(awarded_at=DUE)
    authors = type(posts[0].author).objects.filter(pk=posts[0].author_id)
    authors.update(apex_banned_until=DUE + timedelta(days=1))
    publish_provisional_hof(now=DUE)
    assert placed() == titles(*range(1, 11))
    authors.update(apex_banned_until=None)
    assert compute(force=True) == 10
    assert placed() == titles(*range(10))
