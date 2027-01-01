from celery import shared_task

from apps.clans import application_services, succession_services


@shared_task(ignore_result=True)
def expire_applications_task() -> None:
    application_services.expire_applications()


@shared_task(ignore_result=True)
def replace_inactive_leaders_task() -> None:
    succession_services.replace_inactive_leaders()
