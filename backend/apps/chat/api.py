from typing import Annotated

from django.http import HttpRequest
from ninja import Query, Router, Status
from ninja.security import django_auth

from apps.chat import message_services, mute_services, report_services, room_services, selectors
from apps.chat.schemas import (
    ChatMessageIn,
    ChatMessageOut,
    ChatMessagePageOut,
    ChatMuteIn,
    ChatMuteOut,
    ChatReadIn,
    ChatReportIn,
    ChatRoomIn,
    ChatRoomOut,
    ChatRoomsOut,
    ChatRoomUpdateIn,
)
from apps.flags.decorators import require_feature
from apps.tracker.selectors import MAX_ID
from common.auth import onboarded_auth
from common.errors import ErrorOut

router = Router(tags=["chat"])

MessageId = Annotated[int, Query(ge=0, le=MAX_ID)]


def _errors(*statuses: int) -> dict[int, type[ErrorOut]]:
    # 400 also covers FEATURE_DISABLED, which every endpoint here can answer.
    return dict.fromkeys((400, *statuses), ErrorOut)


@router.get(
    "/clans/{slug}/rooms", response={200: ChatRoomsOut, **_errors(401, 404)}, auth=django_auth
)
@require_feature("clans.chat")
def list_rooms(request: HttpRequest, slug: str):
    """The rooms the caller may enter, the main one first."""
    return selectors.list_rooms(slug, request.auth)


@router.post(
    "/clans/{slug}/rooms",
    response={201: ChatRoomOut, **_errors(401, 403, 404, 409, 422)},
    auth=onboarded_auth,
)
@require_feature("clans.chat")
def create_room(request: HttpRequest, slug: str, payload: ChatRoomIn):
    room = room_services.create_room(request.auth, slug, **payload.model_dump())
    return Status(201, selectors.room_out(room, request.auth))


@router.patch(
    "/rooms/{room_id}",
    response={200: ChatRoomOut, **_errors(401, 403, 404, 409, 422)},
    auth=onboarded_auth,
)
@require_feature("clans.chat")
def update_room(request: HttpRequest, room_id: int, payload: ChatRoomUpdateIn):
    room = room_services.update_room(
        request.auth, room_id, **payload.model_dump(exclude_unset=True)
    )
    return selectors.room_out(room, request.auth)


@router.delete(
    "/rooms/{room_id}", response={204: None, **_errors(401, 403, 404)}, auth=onboarded_auth
)
@require_feature("clans.chat")
def archive_room(request: HttpRequest, room_id: int):
    """Close the room for good."""
    room_services.archive_room(request.auth, room_id)
    return Status(204, None)


@router.get(
    "/rooms/{room_id}/messages",
    response={200: ChatMessagePageOut, **_errors(401, 404, 422)},
    auth=django_auth,
)
@require_feature("clans.chat")
def list_messages(
    request: HttpRequest,
    room_id: int,
    before: MessageId | None = None,
    after: MessageId | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 50,
):
    """The newest messages, or those before or after one. Always oldest first."""
    return selectors.list_messages(room_id, request.auth, before=before, after=after, limit=limit)


@router.post(
    "/rooms/{room_id}/messages",
    response={200: ChatMessageOut, **_errors(401, 403, 404, 409, 422, 429)},
    auth=onboarded_auth,
)
@require_feature("clans.chat")
def send_message(request: HttpRequest, room_id: int, payload: ChatMessageIn):
    """Send a message. Trying again with the same `client_id` returns the one already saved."""
    message = message_services.send_message(request.auth, room_id, **payload.model_dump())
    return selectors.get_message_out(message)


@router.post(
    "/rooms/{room_id}/read", response={204: None, **_errors(401, 403, 404)}, auth=onboarded_auth
)
@require_feature("clans.chat")
def mark_read(request: HttpRequest, room_id: int, payload: ChatReadIn):
    """The caller has read the room up to this message. Never moves backwards."""
    message_services.mark_read(request.auth, room_id, payload.message_id)
    return Status(204, None)


@router.delete(
    "/messages/{message_id}", response={204: None, **_errors(401, 403, 404)}, auth=onboarded_auth
)
@require_feature("clans.chat")
def delete_message(request: HttpRequest, message_id: int):
    """Delete the caller's own message, or that of somebody with a lower role."""
    message_services.delete_message(request.auth, message_id)
    return Status(204, None)


@router.post(
    "/messages/{message_id}/report",
    response={204: None, **_errors(401, 403, 404, 409, 422, 429)},
    auth=onboarded_auth,
)
@require_feature("clans.chat")
def report_message(request: HttpRequest, message_id: int, payload: ChatReportIn):
    report_services.report_message(request.auth, message_id, reason=payload.reason)
    return Status(204, None)


@router.put(
    "/clans/{slug}/mutes/{username}",
    response={200: ChatMuteOut, **_errors(401, 403, 404, 422)},
    auth=onboarded_auth,
)
@require_feature("clans.chat")
def mute_member(request: HttpRequest, slug: str, username: str, payload: ChatMuteIn):
    """Keep somebody with a lower role from sending, from now on."""
    membership = mute_services.mute_member(request.auth, slug, username, hours=payload.hours)
    return {"username": membership.user.username, "muted_until": membership.muted_until}


@router.delete(
    "/clans/{slug}/mutes/{username}",
    response={204: None, **_errors(401, 403, 404)},
    auth=onboarded_auth,
)
@require_feature("clans.chat")
def unmute_member(request: HttpRequest, slug: str, username: str):
    mute_services.unmute_member(request.auth, slug, username)
    return Status(204, None)
