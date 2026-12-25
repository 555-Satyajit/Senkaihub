"""Which Hall of Fame finalists still need their automatic checks.

Finalists appear whenever a scope is computed or a revoked entry is replaced, so the checks look
for provisional entries instead of being called from every place that writes one. Publishing never
waits for them: a check that fails only leaves less evidence.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.posts.models import HallOfFameEntry
from apps.posts.periods import PeriodType, period_bounds

from .saucenao import was_checked
from .shard_anomalies import ShardLogUnavailable, check_shard_anomalies

logger = logging.getLogger(__name__)

# Longer than the review window, so a finalist is normally checked once per period.
CHECKED_TTL = 3 * 24 * 60 * 60
# This close to publishing, a check without the shard log beats no check. Leaves the hourly run
# more than one try.
LAST_CHANCE = timedelta(hours=3)


def _finalists():
    return HallOfFameEntry.objects.filter(
        status=HallOfFameEntry.Status.PROVISIONAL, post__isnull=False
    ).order_by()


def periods_in_review() -> list[tuple[str, str]]:
    """Closed periods with provisional entries. Ones computed early are rebuilt at the close."""
    now = timezone.now()
    periods = _finalists().values_list("period_type", "period_key").distinct()
    return sorted(period for period in periods if period_bounds(*period)[1] <= now)


def check_period_anomalies(period_type: PeriodType, period_key: str) -> int:
    """Check each finalist of a period once, whatever scopes it is in. Returns signals added.

    While the shard log can't be read, a finalist waits for a later run until its last chance.
    """
    entries = _finalists().filter(period_type=period_type, period_key=period_key)
    review = timedelta(hours=settings.APEX_HOF_REVIEW_HOURS)
    due_soon = set(
        entries.filter(awarded_at__lte=timezone.now() - review + LAST_CHANCE).values_list(
            "post_id", flat=True
        )
    )
    added = 0
    for post_id in sorted(set(entries.values_list("post_id", flat=True))):
        checked_key = f"integrity:anomaly:{period_key}:{post_id}"
        try:
            if cache.get(checked_key):
                continue
            added += check_shard_anomalies(
                post_id, period_type, period_key, needs_log=post_id not in due_soon
            )
            cache.set(checked_key, 1, timeout=CHECKED_TTL)
        except ShardLogUnavailable:
            logger.warning("Shard log unavailable; post %s waits for the next run", post_id)
        except Exception:
            logger.exception("Shard anomaly check failed for post %s", post_id)
    return added


def posts_to_search() -> list[int]:
    """Finalists whose image wasn't looked up yet; none without an API key.

    Best ranks first across all periods, so a short budget still covers every winner.
    """
    if not settings.SAUCENAO_API_KEY:
        return []
    in_review = set(periods_in_review())
    entries = _finalists().order_by("rank", "pk")
    # An ordered set: a post can be in several scopes and periods.
    post_ids = dict.fromkeys(
        post_id
        for post_id, *period in entries.values_list("post_id", "period_type", "period_key")
        if tuple(period) in in_review
    )
    return [post_id for post_id in post_ids if not was_checked(post_id)]
