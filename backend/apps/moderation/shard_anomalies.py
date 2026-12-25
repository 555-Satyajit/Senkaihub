"""Looks for Soul Shard farming on Hall of Fame finalists. Evidence for an admin, never a penalty.

Every check has innocent explanations (carrier-grade NAT, a viral hour, a young community), so one
alone only records a signal. Two or more also hold the post until an admin decides.
"""

import logging
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q

from apps.posts.models import Post, SoulShard
from apps.posts.periods import PeriodType, period_bounds
from apps.posts.selectors import shard_events
from apps.posts.services import hold_post
from apps.users.models import User

from .models import IntegritySignal
from .services import record_signal

logger = logging.getLogger(__name__)

ANOMALY_HOLD_REASON = "shard_anomaly"
SPIKE_WINDOW = timedelta(minutes=60)
MAX_LISTED_USERS = 20


@dataclass(frozen=True)
class CountedShard:
    user_id: int
    at: datetime
    onboarded_at: datetime | None
    ip_hash: str = ""  # empty when the shard log doesn't cover it


class ShardLogUnavailable(Exception):
    """The shard log couldn't be read, so shared IPs can't be seen. Try again later."""


def _counted_shards(
    post: Post, start: datetime, end: datetime, needs_log: bool
) -> list[CountedShard]:
    """The shards behind the post's score, with the exact time and IP hash where still logged.

    The log keeps 30 days and about 5000 toggles, so older shards only have their database time.
    """
    rows = list(
        SoulShard.objects.filter(
            post=post, counts_for_apex=True, created_at__gte=start, created_at__lt=end
        ).values_list("user_id", "created_at", "user__onboarded_at")
    )
    logged = {}
    try:
        for event in shard_events(post.pk, start):
            if event.op == "add" and event.at < end:
                logged[event.user_id] = event  # the last one is the shard that still stands
    except Exception as exc:
        if needs_log:
            raise ShardLogUnavailable from exc
        logger.warning("Shard log unavailable for post %s; using the database", post.pk)
    shards = []
    for user_id, created_at, onboarded_at in rows:
        event = logged.get(user_id)
        at, ip_hash = (event.at, event.ip_hash) if event else (created_at, "")
        shards.append(CountedShard(user_id, at, onboarded_at, ip_hash))
    return shards


def _listed(user_ids: Iterable[int]) -> list[int]:
    return sorted(user_ids)[:MAX_LISTED_USERS]


def _spike(shards: list[CountedShard]) -> dict | None:
    if len(shards) < settings.ANOMALY_SPIKE_MIN_SHARDS:
        return None
    times = sorted(shard.at for shard in shards)
    best, best_start, first = 0, times[0], 0
    for last, at in enumerate(times):
        while at - times[first] > SPIKE_WINDOW:
            first += 1
        if last - first + 1 > best:
            best, best_start = last - first + 1, times[first]
    if best < settings.ANOMALY_SPIKE_SHARE * len(times):
        return None
    return {"shards": best, "of": len(times), "from": best_start.isoformat()}


def _ip_cluster(shards: list[CountedShard]) -> dict | None:
    by_ip = defaultdict(set)
    for shard in shards:
        if shard.ip_hash:
            by_ip[shard.ip_hash].add(shard.user_id)
    clusters = [users for users in by_ip.values() if len(users) >= settings.ANOMALY_IP_CLUSTER_MIN]
    if not clusters:
        return None
    # The hashes stay out of the evidence: which accounts share one is all an admin needs.
    clusters.sort(key=len, reverse=True)
    return {"largest": len(clusters[0]), "clusters": [_listed(users) for users in clusters[:5]]}


def _young_accounts(shards: list[CountedShard], end: datetime) -> dict | None:
    cutoff = end - timedelta(days=settings.ANOMALY_YOUNG_ACCOUNT_DAYS)
    young = [s.user_id for s in shards if s.onboarded_at is None or s.onboarded_at > cutoff]
    if not young or len(young) < settings.ANOMALY_YOUNG_SHARE * len(shards):
        return None
    evidence = {"accounts": len(young), "of": len(shards), "users": _listed(young)}
    # On a young site nearly everyone is new, which says nothing about this post.
    site = User.objects.filter(onboarded_at__lt=end).aggregate(
        total=Count("pk"), young=Count("pk", filter=Q(onboarded_at__gt=cutoff))
    )
    if site["young"] >= settings.ANOMALY_YOUNG_SHARE * site["total"]:
        evidence["usual_for_site"] = True
    return evidence


def _ring(author_id: int, shards: list[CountedShard], end: datetime) -> dict | None:
    """Sharders the author shards back, who give most of their own shards to this author."""
    recent = SoulShard.objects.filter(
        created_at__gte=end - timedelta(days=settings.ANOMALY_RING_DAYS), created_at__lt=end
    )
    repaid = recent.filter(
        user_id=author_id, post__author_id__in=[shard.user_id for shard in shards]
    ).values_list("post__author_id", flat=True)
    given = (
        recent.filter(user_id__in=set(repaid))
        .values("user_id")
        .annotate(total=Count("pk"), here=Count("pk", filter=Q(post__author_id=author_id)))
        .order_by()
    )
    ring = [
        row["user_id"]
        for row in given
        # Someone's only shard is 100% of what they gave, which isn't a pattern yet.
        if row["total"] >= settings.ANOMALY_RING_MIN_GIVEN
        and row["here"] >= max(1, settings.ANOMALY_RING_SHARE * row["total"])
    ]
    if len(ring) < settings.ANOMALY_RING_MIN:
        return None
    return {"accounts": len(ring), "users": _listed(ring)}


def find_anomalies(
    post: Post, period_type: PeriodType, period_key: str, *, needs_log: bool = False
) -> dict[str, dict]:
    """{check: evidence} for the checks that triggered on the post's shards of one period.

    With needs_log, raises ShardLogUnavailable instead of going on without IP hashes.
    """
    start, end = period_bounds(period_type, period_key)
    shards = _counted_shards(post, start, end, needs_log)
    if not shards:
        return {}
    found = {
        "spike": _spike(shards),
        "ip_cluster": _ip_cluster(shards),
        "young_accounts": _young_accounts(shards, end),
        "ring": _ring(post.author_id, shards, end),
    }
    return {check: evidence for check, evidence in found.items() if evidence}


def check_shard_anomalies(
    post_id: int, period_type: PeriodType, period_key: str, *, needs_log: bool = False
) -> bool:
    """Record a finalist's anomalies for one period, once. Returns whether a signal was added.

    Checks an admin already dismissed on this post don't hold it again in another period, and
    neither does having as many young accounts as the whole site; both are still recorded.
    """
    post = Post.objects.filter(pk=post_id).first()
    if post is None or post.apex_status == Post.ApexStatus.EXCLUDED:
        return False
    evidence = find_anomalies(post, period_type, period_key, needs_log=needs_log)
    if not evidence:
        return False

    dedupe_key = f"anomaly:{period_key}"
    with transaction.atomic():
        # The post first, then its signals: the same lock order as decide_post.
        post = Post.objects.select_for_update().filter(pk=post_id).first()
        if post is None:
            return False
        earlier = list(
            IntegritySignal.objects.filter(post=post, kind=IntegritySignal.Kind.SHARD_ANOMALY)
        )
        if any(signal.dedupe_key == dedupe_key for signal in earlier):
            return False
        dismissed = {
            check
            for signal in earlier
            if signal.status == IntegritySignal.Status.DISMISSED
            for check in signal.details.get("checks", [])
        }
        telling = {check for check, found in evidence.items() if not found.get("usual_for_site")}
        holds = len(telling) >= 2 and not telling <= dismissed
        record_signal(
            kind=IntegritySignal.Kind.SHARD_ANOMALY,
            severity=IntegritySignal.Severity.MEDIUM,
            post=post,
            subject_user=post.author,
            details={
                "period": period_key,
                "checks": sorted(evidence),
                "holds": holds,  # also read by queue_services, when reports held the post first
                **evidence,
            },
            dedupe_key=dedupe_key,
        )
        if holds:
            hold_post(post, ANOMALY_HOLD_REASON)
    return True
