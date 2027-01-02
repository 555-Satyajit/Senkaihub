"""User reports: evidence for admins, and an automatic hold from The Apex when enough agree.

Separate from services.py so posts can import that module without a circular import.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.posts.models import Post
from apps.posts.selectors import _visibility_q
from apps.posts.services import hold_post
from common.errors import RuleViolation
from common.external_url import validate_external_url

from .models import IntegritySignal, MemberReport, Report
from .schemas import ReportIn
from .services import record_signal

logger = logging.getLogger(__name__)

MAX_REPORT_NOTE = 500
QUOTA_WINDOW = timedelta(hours=24)
HOLD_REASON = "reports"  # Post.apex_status_reason of a hold made here
HIGH_SEVERITY_REASONS = {Report.Reason.NSFW, Report.Reason.STOLEN_ART}


def report_post(reporter, data: ReportIn) -> Report:
    """Record a report, add it to the post's evidence, and hold the post if reports weigh enough."""
    post = Post.objects.filter(_visibility_q(reporter), public_id=data.post_id).first()
    if post is None:
        raise _post_not_found()
    if post.author_id == reporter.pk:
        raise RuleViolation("own_post", "You can't report your own post.")

    source_url = data.source_url.strip()
    if source_url:
        validate_external_url(source_url, status=400)
    elif data.reason == Report.Reason.STOLEN_ART:
        raise RuleViolation("source_url_required", "Add a link to the original artwork.")
    note = data.note.strip()
    if len(note) > MAX_REPORT_NOTE:
        raise RuleViolation("note_too_long", f"Notes can be up to {MAX_REPORT_NOTE} characters.")

    with transaction.atomic():
        # One report at a time per post, so counts, weights and the hold see every earlier one.
        # Admin decisions (queue_services.decide_post) take the same lock first.
        post = Post.objects.select_for_update().filter(pk=post.pk).first()
        if post is None:
            raise _post_not_found()
        if Report.objects.filter(reporter=reporter, post=post, reason=data.reason).exists():
            raise RuleViolation(
                "already_reported", "You already reported this post for that reason.", status=409
            )
        check_quota(reporter)
        signal = _open_signal(post, data.reason)
        report = Report.objects.create(
            reporter=reporter,
            post=post,
            reason=data.reason,
            source_url=source_url,
            note=note,
            signal=signal,
        )
        signal_reports = Report.objects.filter(signal=signal)
        signal.details = {
            **signal.details,
            "reports": signal_reports.count(),
            "weight": report_weight(signal_reports, post),
        }
        signal.save(update_fields=["details"])

        open_reports = Report.objects.filter(post=post, signal__status=IntegritySignal.Status.OPEN)
        if report_weight(open_reports, post) >= settings.INTEGRITY_REPORT_HOLD_WEIGHT:
            hold_post(post, HOLD_REASON)
    return report


def _post_not_found() -> RuleViolation:
    return RuleViolation("not_found", "Post not found.", status=404)


def _overruled_reporters(post: Post) -> QuerySet[Report]:
    """Ids of people whose report on this post an admin already dismissed or released it despite.

    They can still report it for another reason, which admins see, but no longer help hold it.
    """
    overruled = Q(signal__status=IntegritySignal.Status.DISMISSED)
    if post.apex_status == Post.ApexStatus.ELIGIBLE and post.apex_status_changed_at:
        # An eligible post's last status change is its release.
        overruled |= Q(created_at__lte=post.apex_status_changed_at)
    # Without the null of an erased account, which would make SQL's NOT IN leave out everyone.
    reports = Report.objects.filter(overruled, post=post, reporter__isnull=False)
    return reports.order_by().values("reporter_id")


def reports_settled(post: Post) -> bool:
    """Whether reports hold this post but none of them is open or was confirmed since the hold."""
    if post.apex_status != Post.ApexStatus.HELD or post.apex_status_reason != HOLD_REASON:
        return False
    still_stands = Q(status=IntegritySignal.Status.OPEN) | Q(
        status=IntegritySignal.Status.CONFIRMED, resolved_at__gte=post.apex_status_changed_at
    )
    signals = IntegritySignal.objects.filter(post=post, kind=IntegritySignal.Kind.REPORT)
    return not signals.filter(still_stands).exists()


def report_weight(reports: QuerySet[Report], post: Post) -> float:
    """Summed trust weight of the people behind these reports of `post`.

    Each person counts once, however many reasons they gave, so nobody can hold a post alone by
    reporting it twice. People an admin already overruled on this post don't count.
    """
    reports = reports.exclude(reporter__in=_overruled_reporters(post))
    levels = dict(reports.order_by().values_list("reporter_id", "reporter__trust_level"))
    return float(sum(settings.TRUST_REPORT_WEIGHTS.get(level, 0) for level in levels.values()))


def check_quota(reporter) -> None:
    """At most REPORTS_PER_DAY per reporter, about posts, people and comments together. Counted in
    the cache or, if it's down, in the DB."""
    key = f"moderation:reports:{reporter.pk}"
    try:
        if cache.add(key, 1, timeout=int(QUOTA_WINDOW.total_seconds())):
            return
        count = cache.incr(key)
    except Exception:  # unreachable, or the key expired between add() and incr()
        logger.warning("Report quota read from the database", exc_info=True)
        since = timezone.now() - QUOTA_WINDOW
        recent = {"reporter": reporter, "created_at__gte": since}
        count = (
            Report.objects.filter(**recent).count()
            + MemberReport.objects.filter(**recent).count()
            + 1
        )
    if count > settings.REPORTS_PER_DAY:
        raise RuleViolation(
            "too_many_reports", "You've sent a lot of reports. Try again tomorrow.", status=429
        )


def _open_signal(post: Post, reason: str) -> IntegritySignal:
    """The post's open signal for this reason, locked, or a new one.

    A decided signal is never added to: admins don't see it again, and its reporters have already
    been credited. The first signal's key is `report:<reason>`, later ones add `:2`, `:3`...
    """
    base_key = f"report:{reason}"
    signals = list(
        IntegritySignal.objects.select_for_update()
        .filter(post=post, kind=IntegritySignal.Kind.REPORT)
        .filter(Q(dedupe_key=base_key) | Q(dedupe_key__startswith=f"{base_key}:"))
        .order_by("pk")
    )
    for signal in signals:
        if signal.status == IntegritySignal.Status.OPEN:
            return signal
    high = reason in HIGH_SEVERITY_REASONS
    return record_signal(
        kind=IntegritySignal.Kind.REPORT,
        severity=IntegritySignal.Severity.HIGH if high else IntegritySignal.Severity.MEDIUM,
        post=post,
        subject_user=post.author,
        details={"reason": str(reason)},
        dedupe_key=f"{base_key}:{len(signals) + 1}" if signals else base_key,
    )
