"""Scheduled background tasks for Chronicles catalogue syncing."""

import logging

from celery import shared_task

from apps.tracker.kitsu import KitsuError
from apps.tracker.kitsu_sync import sync_kitsu_catalogue

logger = logging.getLogger(__name__)


@shared_task(ignore_result=True)
def sync_kitsu_catalogue_task(per_kind: int = 100) -> None:
    """Daily incremental sync: pulls the next `per_kind` titles per format from Kitsu."""
    try:
        report = sync_kitsu_catalogue(per_kind=per_kind)
    except KitsuError:
        logger.warning("Daily Kitsu catalogue sync failed; will retry on next schedule.")
        return
    logger.info(
        "Kitsu sync complete: created=%s updated=%s images=%s errors=%s offsets=%s",
        report.created,
        report.updated,
        report.images_uploaded,
        report.image_errors,
        report.per_kind_offsets,
    )
