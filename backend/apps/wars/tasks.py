from celery import shared_task

from apps.wars import schedule


@shared_task(ignore_result=True)
def advance_wars_task() -> None:
    schedule.advance_wars()
