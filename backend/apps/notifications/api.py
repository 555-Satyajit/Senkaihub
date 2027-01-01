from django.http import HttpRequest
from ninja import Router, Status
from ninja.throttling import UserRateThrottle

from apps.flags.decorators import require_feature
from apps.notifications import preferences, push_devices, selectors, services
from apps.notifications.schemas import (
    NotificationOut,
    NotificationPageOut,
    NotificationReadIn,
    NotificationSettingsIn,
    NotificationSettingsOut,
    PushConfigOut,
    PushDeviceIn,
    PushDeviceRemoveIn,
    UnreadCountOut,
)
from common.auth import onboarded_auth
from common.errors import ErrorOut

router = Router(tags=["notifications"], auth=onboarded_auth)


class PushDeviceThrottle(UserRateThrottle):
    scope = "push_devices"  # its own count, apart from other endpoints limited per user


@router.get("/", response={200: NotificationPageOut, 400: ErrorOut, 401: ErrorOut})
@require_feature("notifications")
def list_notifications(
    request: HttpRequest, cursor: str | None = None, unread: bool = False, clans: bool = False
):
    """The caller's notifications, newest first."""
    return selectors.list_notifications(request.auth, cursor=cursor, unread=unread, clans=clans)


@router.get("/unread-count", response={200: UnreadCountOut, 400: ErrorOut, 401: ErrorOut})
@require_feature("notifications")
def unread_count(request: HttpRequest):
    return {"count": selectors.unread_count(request.auth)}


@router.post("/read", response={200: UnreadCountOut, 400: ErrorOut, 401: ErrorOut, 422: ErrorOut})
@require_feature("notifications")
def mark_read(request: HttpRequest, payload: NotificationReadIn):
    """Mark some or all as read. Ids that aren't the caller's are ignored. Returns what is left."""
    services.mark_read(request.auth, payload.ids)
    return {"count": selectors.unread_count(request.auth)}


@router.get("/settings", response={200: NotificationSettingsOut, 400: ErrorOut, 401: ErrorOut})
@require_feature("notifications")
def get_settings(request: HttpRequest):
    """What the caller is told about, with the choices each group allows, and their popups."""
    return preferences.get_settings(request.auth)


@router.patch(
    "/settings",
    response={200: NotificationSettingsOut, 400: ErrorOut, 401: ErrorOut, 422: ErrorOut},
)
@require_feature("notifications")
def update_settings(request: HttpRequest, payload: NotificationSettingsIn):
    """Change what is sent, and nothing if any of it is invalid. Returns all settings."""
    preferences.update_settings(request.auth, **payload.model_dump(exclude_unset=True))
    return preferences.get_settings(request.auth)


@router.get(
    "/{int:notification_id}",
    response={200: NotificationOut, 400: ErrorOut, 401: ErrorOut, 404: ErrorOut},
)
@require_feature("notifications")
def get_notification(request: HttpRequest, notification_id: int):
    """One of the caller's own. A popup without details links to it by its id alone."""
    return selectors.get_notification(request.auth, notification_id)


@router.get("/push", response={200: PushConfigOut, 401: ErrorOut})
def push_config(request: HttpRequest):
    """Whether this server can send pushes, and the public key a browser subscribes with."""
    return push_devices.push_config()


@router.post(
    "/push/devices",
    response={204: None, 400: ErrorOut, 401: ErrorOut, 422: ErrorOut, 429: ErrorOut},
    throttle=[PushDeviceThrottle("30/m")],
)
@require_feature("notifications.push")
def save_push_device(request: HttpRequest, payload: PushDeviceIn):
    """Send the caller's notifications to this browser too, and to nobody else's from now on."""
    push_devices.save_device(
        request.auth, session_key=request.session.session_key, **payload.model_dump()
    )
    return Status(204, None)


# Without the flag, so that nobody is stuck with a device. A POST, because the address is a secret
# that must not end up in a URL.
@router.post("/push/devices/remove", response={204: None, 401: ErrorOut, 422: ErrorOut})
def remove_push_device(request: HttpRequest, payload: PushDeviceRemoveIn):
    """Stop sending to this browser. An address that isn't the caller's is ignored."""
    push_devices.remove_device(request.auth, payload.endpoint)
    return Status(204, None)
