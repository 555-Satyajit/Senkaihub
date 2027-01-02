import logging

from celery import shared_task
from django.conf import settings

from apps.posts.periods import PeriodType

from . import finalist_checks, kept_records, saucenao

logger = logging.getLogger(__name__)


@shared_task(ignore_result=True)
def check_hof_finalists_task() -> None:
    """Queue the automatic checks of every Hall of Fame finalist that is still in review.

    Runs after each compute, and hourly for finalists that replaced a revoked entry.
    """
    for period_type, period_key in finalist_checks.periods_in_review():
        check_shard_anomalies_task.delay(period_type, period_key)
    for index, post_id in enumerate(finalist_checks.posts_to_search()):
        # Spaced out, because SauceNAO also limits searches per 30 seconds. A second more than
        # the minimum, so a search that starts early doesn't find the slot still taken.
        check_reverse_image_task.apply_async(
            (post_id,), countdown=index * (settings.SAUCENAO_MIN_INTERVAL_SECONDS + 1)
        )


@shared_task(ignore_result=True)
def check_shard_anomalies_task(period_type: PeriodType, period_key: str) -> int:
    """Look for shard farming on one period's finalists."""
    added = finalist_checks.check_period_anomalies(period_type, period_key)
    logger.info("Shard anomalies %s %s: %d new signals", period_type, period_key, added)
    return added


@shared_task(ignore_result=True)
def purge_kept_records_task() -> int:
    """Daily: drop the records of erased accounts whose strikes, ban or lock are over."""
    return kept_records.delete_expired_records()


RATE_LIMIT_RETRIES = 3


@shared_task(bind=True, ignore_result=True, max_retries=RATE_LIMIT_RETRIES)
def check_reverse_image_task(self, post_id: int) -> None:
    """Search one finalist's image on SauceNAO."""
    try:
        saucenao.check_reverse_image(post_id)
    except saucenao.RateLimited:
        if self.request.retries >= RATE_LIMIT_RETRIES:
            logger.warning("SauceNAO is still busy; post %s waits for the next run", post_id)
            return
        raise self.retry(countdown=60 * 2**self.request.retries) from None
