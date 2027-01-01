from celery import shared_task

from apps.notifications import services


@shared_task(ignore_result=True)
def purge_old_notifications_task() -> None:
    services.purge_old_notifications()
