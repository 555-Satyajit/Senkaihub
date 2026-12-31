from celery import shared_task

from apps.clans import application_services


@shared_task(ignore_result=True)
def expire_applications_task() -> None:
    application_services.expire_applications()
