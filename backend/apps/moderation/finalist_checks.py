"""Which Hall of Fame finalists still need their automatic checks.

Finalists appear whenever a scope is computed or a revoked entry is replaced, so the checks look
for provisional entries instead of being called from every place that writes one. Publishing never
waits for them: a check that fails only leaves less evidence.
"""

import logging

from django.core.cache import cache
from django.utils import timezone

from apps.posts.models import HallOfFameEntry
from apps.posts.periods import PeriodType, period_bounds

from .shard_anomalies import check_shard_anomalies

logger = logging.getLogger(__name__)

# Longer than the review window, so a finalist is normally checked once per period.
CHECKED_TTL = 3 * 24 * 60 * 60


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
    """Check each finalist of a period once, whatever scopes it is in. Returns signals added."""
    entries = _finalists().filter(period_type=period_type, period_key=period_key)
    added = 0
    for post_id in sorted(set(entries.values_list("post_id", flat=True))):
        checked_key = f"integrity:anomaly:{period_key}:{post_id}"
        try:
            if cache.get(checked_key):
                continue
            added += check_shard_anomalies(post_id, period_type, period_key)
            cache.set(checked_key, 1, timeout=CHECKED_TTL)
        except Exception:
            logger.exception("Shard anomaly check failed for post %s", post_id)
    return added
