import logging

from celery import shared_task

from apps.posts.periods import PeriodType

from . import finalist_checks

logger = logging.getLogger(__name__)


@shared_task(ignore_result=True)
def check_hof_finalists_task() -> None:
    """Queue the automatic checks of every Hall of Fame finalist that is still in review.

    Runs after each compute, and hourly for finalists that replaced a revoked entry.
    """
    for period_type, period_key in finalist_checks.periods_in_review():
        check_shard_anomalies_task.delay(period_type, period_key)


@shared_task(ignore_result=True)
def check_shard_anomalies_task(period_type: PeriodType, period_key: str) -> int:
    """Look for shard farming on one period's finalists."""
    added = finalist_checks.check_period_anomalies(period_type, period_key)
    logger.info("Shard anomalies %s %s: %d new signals", period_type, period_key, added)
    return added
