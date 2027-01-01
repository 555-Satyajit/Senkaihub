from django.http import HttpRequest
from ninja import Router
from ninja.security import django_auth

from apps.flags.decorators import require_feature
from apps.notifications import selectors, services
from apps.notifications.schemas import NotificationPageOut, NotificationReadIn, UnreadCountOut
from common.errors import ErrorOut

router = Router(tags=["notifications"], auth=django_auth)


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
