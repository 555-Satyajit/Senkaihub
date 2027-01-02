from celery import shared_task

from apps.exports import services

MAX_RETRIES = 3
TIME_LIMIT = 30 * 60  # seconds


@shared_task(bind=True, ignore_result=True, max_retries=MAX_RETRIES, soft_time_limit=TIME_LIMIT)
def build_export_task(self, export_id: str) -> None:
    """Whatever goes wrong, it is tried a few times and then fails, so the person can ask again."""
    try:
        services.build_export(export_id)
    except Exception as exc:
        if self.request.retries >= MAX_RETRIES:
            services.fail_export(export_id)
            raise
        raise self.retry(exc=exc, countdown=10 * 2**self.request.retries) from exc


@shared_task(ignore_result=True)
def purge_exports_task() -> None:
    services.purge_exports()
