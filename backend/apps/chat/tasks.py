from celery import shared_task

from apps.chat import message_services


@shared_task(ignore_result=True)
def erase_deleted_messages_task() -> None:
    message_services.erase_deleted_messages()
