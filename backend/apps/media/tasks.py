from celery import shared_task
from django.db import DatabaseError

from apps.media import duplicates, services, storage
from apps.media.models import MediaUpload
from apps.media.scanners import ScannerUnavailable

MAX_RETRIES = 3


def _process_with_retries(task, process, upload_id: str) -> None:
    """Retry R2 and scanner outages with backoff, then fail the upload.

    It is never left processing, and never published without a scan that must not be skipped.
    """
    try:
        process(upload_id)
    except (*storage.STORAGE_ERRORS, ScannerUnavailable) as exc:
        if task.request.retries >= MAX_RETRIES:
            unscanned = isinstance(exc, ScannerUnavailable)
            services.fail_upload(upload_id, "scan_unavailable" if unscanned else "processing_error")
            return
        raise task.retry(exc=exc, countdown=2**task.request.retries) from exc


@shared_task(bind=True, max_retries=MAX_RETRIES)
def process_banner_upload_task(self, upload_id: str) -> None:
    _process_with_retries(self, services.process_banner_upload, upload_id)


@shared_task(bind=True, max_retries=MAX_RETRIES)
def process_post_upload_task(self, upload_id: str) -> None:
    _process_with_retries(self, services.process_post_upload, upload_id)


@shared_task(bind=True, max_retries=MAX_RETRIES)
def process_proof_upload_task(self, upload_id: str) -> None:
    _process_with_retries(self, services.process_proof_upload, upload_id)


@shared_task(bind=True, max_retries=MAX_RETRIES)
def process_clan_upload_task(self, upload_id: str) -> None:
    _process_with_retries(self, services.process_clan_upload, upload_id)


# The task that processes each kind of upload once it is confirmed.
PROCESS_TASKS = {
    MediaUpload.Kind.BANNER: process_banner_upload_task,
    MediaUpload.Kind.POST: process_post_upload_task,
    MediaUpload.Kind.PROOF: process_proof_upload_task,
    MediaUpload.Kind.CLAN_CREST: process_clan_upload_task,
    MediaUpload.Kind.CLAN_BANNER: process_clan_upload_task,
}


@shared_task(
    ignore_result=True, autoretry_for=(DatabaseError,), retry_backoff=True, max_retries=MAX_RETRIES
)
def check_duplicate_image_task(post_id: int) -> None:
    """Look for other people's posts with the same image as this new post."""
    duplicates.check_duplicate_image(post_id)


@shared_task(ignore_result=True)
def check_missed_duplicates_task() -> None:
    """Hourly: make up for checks that were lost, for example while the broker was down."""
    duplicates.check_missed_duplicates()


@shared_task
def purge_discarded_banners_task() -> None:
    """Hourly cleanup for every kind of upload.

    Keeps its original name: the database scheduler would go on running a renamed task's old row.
    """
    services.fail_abandoned_uploads()
    services.discard_unused_post_uploads()
    services.purge_leftover_files()
