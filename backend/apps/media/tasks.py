from celery import shared_task

from apps.media import services, storage
from apps.media.models import MediaUpload

MAX_RETRIES = 3


@shared_task(bind=True, max_retries=MAX_RETRIES)
def process_banner_upload_task(self, upload_id: str) -> None:
    try:
        services.process_banner_upload(upload_id)
    except storage.STORAGE_ERRORS as exc:
        if self.request.retries >= MAX_RETRIES:
            services.fail_upload(upload_id, "processing_error")
            return
        raise self.retry(exc=exc, countdown=2**self.request.retries) from exc


# The task that processes each kind of upload once it is confirmed.
PROCESS_TASKS = {MediaUpload.Kind.BANNER: process_banner_upload_task}


@shared_task
def purge_discarded_banners_task() -> None:
    services.purge_discarded_banners()
