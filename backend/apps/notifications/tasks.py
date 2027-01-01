import logging

from celery import shared_task

from apps.notifications import push_delivery, services

logger = logging.getLogger(__name__)

PUSH_RETRIES = 3


@shared_task(ignore_result=True)
def purge_old_notifications_task() -> None:
    services.purge_old_notifications()


@shared_task(ignore_result=True)
def send_pushes_task(notification_ids: list[int]) -> None:
    """Queue one push per device, so that trying one again never repeats another."""
    for notification_id, device_id in push_delivery.devices_to_notify(notification_ids):
        try:
            send_push_task.delay(notification_id, device_id)
        except Exception:
            logger.exception("Could not queue a push to device %s", device_id)


@shared_task(bind=True, ignore_result=True, max_retries=PUSH_RETRIES)
def send_push_task(self, notification_id: int, device_id: int) -> None:
    """Every try checks again whether it may still be sent."""
    try:
        push_delivery.send_push(notification_id, device_id)
    except push_delivery.PushServiceBusy as error:
        if self.request.retries >= PUSH_RETRIES:
            logger.warning("Gave up on a push to device %s: %s", device_id, error)
            return
        # After 30 seconds, 2 minutes and 8 minutes.
        raise self.retry(countdown=30 * 4**self.request.retries) from None
