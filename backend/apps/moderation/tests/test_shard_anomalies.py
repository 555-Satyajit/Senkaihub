"""Shard anomaly checks on Hall of Fame finalists (#65)."""

from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.moderation import finalist_checks, shard_anomalies
from apps.moderation.models import IntegritySignal
from apps.moderation.queue_services import decide_signal
from apps.moderation.shard_anomalies import check_shard_anomalies, find_anomalies
from apps.moderation.tasks import check_hof_finalists_task
from apps.posts.models import HallOfFameEntry, Post, PostCategory, SoulShard
from apps.posts.periods import period_bounds
from apps.posts.selectors import ShardEvent
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

PERIOD = ("weekly", "2026-W20")
START, END = period_bounds(*PERIOD)
MATURE = END - timedelta(days=200)


@pytest.fixture
def category():
    return PostCategory.objects.create(name="Art", slug="art")


@pytest.fixture
def make_post(category):
    def make_post(**fields):
        fields.setdefault("author", UserFactory(onboarded_at=MATURE))
        return Post.objects.create(category=category, title="Art", **fields)

    return make_post


def shard(post, user, at, counts=True):
    row = SoulShard.objects.create(post=post, user=user, counts_for_apex=counts)
    SoulShard.objects.filter(pk=row.pk).update(created_at=at)


def shard_all(post, count, *, every=timedelta(hours=10), onboarded_at=MATURE, counts=True):
    users = [UserFactory(onboarded_at=onboarded_at) for _ in range(count)]
    for index, user in enumerate(users):
        shard(post, user, START + timedelta(hours=1) + index * every, counts)
    return users


def mature_site(users=20):
    """Enough settled accounts that being new stands out."""
    for _ in range(users):
        UserFactory(onboarded_at=MATURE)


def finalist(post, period=PERIOD, scope="all", rank=1):
    return HallOfFameEntry.objects.create(
        period_type=period[0],
        period_key=period[1],
        scope=scope,
        rank=rank,
        post=post,
        author=post.author,
        score=1,
        status=HallOfFameEntry.Status.PROVISIONAL,
    )


@pytest.fixture
def log(monkeypatch):
    """Replaces the Valkey shard log with a list of events."""
    events = []
    monkeypatch.setattr(shard_anomalies, "shard_events", lambda post_id, since: events)
    return events


def test_organic_shards_trigger_nothing(make_post, log):
    post = make_post()
    for index, user in enumerate(shard_all(post, 12)):
        log.append(ShardEvent(START + timedelta(hours=10 * index), user.id, f"ip{index}", "add"))
    assert find_anomalies(post, *PERIOD) == {}
    assert not check_shard_anomalies(post.id, *PERIOD)


def test_spike_needs_ten_shards_and_half_within_an_hour(make_post):
    post = make_post()
    shard_all(post, 9, every=timedelta(minutes=1))
    assert find_anomalies(post, *PERIOD) == {}
    shard_all(post, 1, every=timedelta(minutes=1))
    assert find_anomalies(post, *PERIOD)["spike"]["shards"] == 10


def test_the_log_time_wins_over_the_database_time(make_post, log):
    post = make_post()
    users = shard_all(post, 12, every=timedelta(minutes=1))
    for index, user in enumerate(users):
        log.append(ShardEvent(START + timedelta(hours=10 * index), user.id, "", "add"))
    assert find_anomalies(post, *PERIOD) == {}


def test_ip_cluster_keeps_the_hash_out_of_the_evidence(make_post, log):
    post = make_post()
    users = shard_all(post, 5)
    log += [ShardEvent(START + timedelta(hours=1), user.id, "secret", "add") for user in users[:3]]
    evidence = find_anomalies(post, *PERIOD)
    assert evidence == {
        "ip_cluster": {"largest": 3, "clusters": [sorted(user.id for user in users[:3])]}
    }


def test_young_accounts(make_post):
    post = make_post()
    shard_all(post, 3)
    shard_all(post, 3, onboarded_at=END - timedelta(days=10))
    assert find_anomalies(post, *PERIOD)["young_accounts"]["accounts"] == 3


def test_shards_that_do_not_count_are_ignored(make_post):
    post = make_post()
    shard_all(post, 12, every=timedelta(minutes=1), counts=False)
    assert find_anomalies(post, *PERIOD) == {}


def test_ring_needs_both_directions(make_post):
    post = make_post()
    members = shard_all(post, 3)
    assert "ring" not in find_anomalies(post, *PERIOD)
    for member in members:
        shard(make_post(author=member), post.author, END - timedelta(days=2))
    assert "ring" not in find_anomalies(post, *PERIOD)  # one shard each is no pattern
    for _ in range(2):
        another = make_post(author=post.author)
        for member in members:
            shard(another, member, END - timedelta(days=2))
    assert find_anomalies(post, *PERIOD)["ring"]["accounts"] == 3
    # One of them mostly shards other people, so only two are left.
    for _ in range(4):
        shard(make_post(), members[0], END - timedelta(days=2))
    assert "ring" not in find_anomalies(post, *PERIOD)


def test_one_check_signals_and_two_hold(make_post):
    mature_site()
    one, two = make_post(), make_post()
    shard_all(one, 5, onboarded_at=END - timedelta(days=1))
    shard_all(two, 10, every=timedelta(minutes=1), onboarded_at=END - timedelta(days=1))
    assert check_shard_anomalies(one.id, *PERIOD)
    assert check_shard_anomalies(two.id, *PERIOD)
    one.refresh_from_db()
    two.refresh_from_db()
    assert (one.apex_status, two.apex_status) == ("eligible", "held")
    signal = IntegritySignal.objects.get(post=two)
    assert signal.details["checks"] == ["spike", "young_accounts"]
    assert (signal.severity, signal.dedupe_key) == ("medium", "anomaly:2026-W20")


def test_young_accounts_do_not_count_towards_a_hold_on_a_young_site(make_post):
    post = make_post()
    shard_all(post, 10, every=timedelta(minutes=1), onboarded_at=END - timedelta(days=1))
    assert check_shard_anomalies(post.id, *PERIOD)
    post.refresh_from_db()
    details = IntegritySignal.objects.get().details
    assert details["checks"] == ["spike", "young_accounts"]
    assert details["young_accounts"]["usual_for_site"]
    assert (details["holds"], post.apex_status) == (False, "eligible")


def test_an_unreadable_log_is_retried_until_the_last_chance(make_post, monkeypatch):
    def broken(post_id, since):
        raise ConnectionError

    mature_site()
    post = make_post()
    users = shard_all(post, 10, every=timedelta(minutes=1))
    entry = finalist(post)
    monkeypatch.setattr(shard_anomalies, "shard_events", broken)
    check_hof_finalists_task()
    assert not IntegritySignal.objects.exists()

    # The log is back: the next run still sees the shared IP.
    events = [ShardEvent(START + timedelta(hours=1), user.id, "ip", "add") for user in users]
    monkeypatch.setattr(shard_anomalies, "shard_events", lambda post_id, since: events)
    check_hof_finalists_task()
    assert "ip_cluster" in IntegritySignal.objects.get().details["checks"]

    # Still broken shortly before publishing: check what the database knows.
    late = make_post()
    shard_all(late, 10, every=timedelta(minutes=1))
    late_entry = finalist(late, rank=2)
    HallOfFameEntry.objects.filter(pk=late_entry.pk).update(
        awarded_at=entry.awarded_at - timedelta(hours=22)
    )
    monkeypatch.setattr(shard_anomalies, "shard_events", broken)
    check_hof_finalists_task()
    assert IntegritySignal.objects.get(post=late).details["checks"] == ["spike"]


def test_dismissed_evidence_never_holds_again(make_post):
    mature_site()
    post = make_post()
    shard_all(post, 10, every=timedelta(minutes=1), onboarded_at=END - timedelta(days=1))
    check_shard_anomalies(post.id, *PERIOD)
    decide_signal(IntegritySignal.objects.get(), by=UserFactory(), confirmed=False)
    post.refresh_from_db()
    assert post.apex_status == "eligible"  # dismissing the last evidence releases it

    assert not check_shard_anomalies(post.id, *PERIOD)
    assert check_shard_anomalies(post.id, "monthly", "2026-05")  # same shards, longer period
    post.refresh_from_db()
    assert post.apex_status == "eligible"
    assert IntegritySignal.objects.filter(status="open").count() == 1


def test_sweep_checks_each_finalist_once_and_picks_up_replacements(make_post, monkeypatch):
    calls = []
    monkeypatch.setattr(
        finalist_checks, "check_shard_anomalies", lambda *args, **kw: bool(calls.append(args))
    )
    post = make_post()
    finalist(post)
    finalist(post, scope="art")
    finalist(make_post(), period=("yearly", "2999"))  # not closed yet
    check_hof_finalists_task()
    check_hof_finalists_task()
    assert calls == [(post.id, *PERIOD)]
    replacement = make_post()
    finalist(replacement, rank=2)
    check_hof_finalists_task()
    assert calls[1:] == [(replacement.id, *PERIOD)]


def test_a_failing_check_does_not_stop_the_others(make_post, monkeypatch):
    first, second = make_post(), make_post()
    finalist(first)
    finalist(second, rank=2)
    seen = []

    def flaky(post_id, *period, **kwargs):
        if post_id == first.id:
            raise RuntimeError
        seen.append(post_id)
        return False

    monkeypatch.setattr(finalist_checks, "check_shard_anomalies", flaky)
    check_hof_finalists_task()
    assert seen == [second.id]


def test_query_count_does_not_grow_with_shards(make_post):
    counts = []
    for size in (5, 25):
        post = make_post()
        shard_all(post, size, every=timedelta(minutes=1))
        with CaptureQueriesContext(
            connection,
        ) as queries:
            find_anomalies(post, *PERIOD)
        counts.append(len(queries))
    assert counts[0] == counts[1] <= 3
