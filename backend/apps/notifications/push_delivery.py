"""Sending one notification to one device, through the push service of its browser."""

import json
import logging
from collections import defaultdict
from datetime import timedelta

import requests
from django.conf import settings
from django.utils import timezone
from pywebpush import WebPushException, webpush

from apps.notifications.models import Notification, PushSubscription
from apps.notifications.popup_settings import are_popups_held_back, get_popup_settings
from apps.notifications.preferences import wanting_popup, wants_popup
from apps.notifications.push_devices import is_push_on
from apps.notifications.push_text import hidden_push_text, push_text
from apps.notifications.selectors import unread_notification

logger = logging.getLogger(__name__)

# How long a push service keeps it for a device that is offline, at most. Older ones aren't sent.
EXPIRES_AFTER = timedelta(days=1)
TIMEOUT_SECONDS = 10


class PushServiceBusy(Exception):
    """It didn't answer, or asked to be tried again later. Says nothing about the device."""


class _NoRedirects(requests.Session):
    """The address was checked when it was saved; where it redirects to was not."""

    def get_redirect_target(self, resp):
        return None


def devices_to_notify(notification_ids: list[int]) -> list[tuple[int, int]]:
    """(notification, device) for every device of the recipients who want these to pop up.

    send_push checks that again, because settings can change in between, and the rest.
    """
    found = Notification.objects.filter(
        pk__in=notification_ids, recipient__push_subscriptions__isnull=False
    ).values_list("pk", "kind", "recipient_id", "recipient__push_subscriptions")
    recipients = defaultdict(set)
    for _, kind, user_id, _ in found:
        recipients[kind].add(user_id)
    wanting = {kind: wanting_popup(user_ids, kind) for kind, user_ids in recipients.items()}
    return [(pk, device_id) for pk, kind, user_id, device_id in found if user_id in wanting[kind]]


def send_push(notification_id: int, device_id: int) -> None:
    """Show it on the device, if its owner may still see it and wants it to pop up right now.

    One that is held back is never sent later; it stays in the bell. Raises PushServiceBusy.
    """
    if not is_push_on():
        return
    device = PushSubscription.objects.select_related("user").filter(pk=device_id).first()
    if device is None or not device.user.is_active:
        return
    session_left = device.session_expires_at - timezone.now()
    if session_left <= timedelta(0):
        return  # the browser looks signed out, and somebody else may be using it
    # Asked for as the device's owner of this moment: it may have moved to somebody else.
    notification = unread_notification(
        device.user, notification_id, since=timezone.now() - EXPIRES_AFTER
    )
    if notification is None:
        return
    popups = get_popup_settings(device.user)
    if are_popups_held_back(popups, timezone.now()):
        return
    if not wants_popup(device.user, notification["kind"]):
        return
    text = hidden_push_text(notification_id) if popups.hides_details else push_text(notification)
    payload = {"id": notification_id, **text, "tag": f"n{notification_id}"}
    headers = {"Urgency": "normal"}
    post = notification["post"]
    if post:
        # News about one post replaces the last, on the device and while waiting for it. A topic
        # has at most 32 characters, which is exactly the id without its dashes.
        payload["tag"] = headers["Topic"] = post["public_id"].hex
    _post(
        device, json.dumps(payload, ensure_ascii=False), headers, min(EXPIRES_AFTER, session_left)
    )


def _post(
    device: PushSubscription, payload: str, headers: dict[str, str], expires_after: timedelta
) -> None:
    """Logs only status codes and error names: messages can contain the address."""
    try:
        with _NoRedirects() as session:
            webpush(
                {
                    "endpoint": device.endpoint,
                    "keys": {"p256dh": device.p256dh, "auth": device.auth},
                },
                payload,
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={"sub": settings.VAPID_SUBJECT},  # new each time: it is changed
                ttl=int(expires_after.total_seconds()),
                timeout=TIMEOUT_SECONDS,
                headers=headers,
                requests_session=session,
            )
    except requests.RequestException as error:
        raise PushServiceBusy(type(error).__name__) from None
    except WebPushException as error:
        status = error.status_code
        if status in (404, 410):
            # The browser is gone. Unless it was saved again just now, so was its row.
            PushSubscription.objects.filter(pk=device.pk, updated_at=device.updated_at).delete()
        elif status == 429 or (status is not None and status >= 500):
            raise PushServiceBusy(f"status {status}") from None
        else:
            logger.error("Push to device %s was refused with status %s", device.pk, status)
    except Exception as error:
        logger.error("Could not send a push to device %s: %s", device.pk, type(error).__name__)
