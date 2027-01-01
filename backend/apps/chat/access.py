"""Finds a room or message for the person asking.

What somebody may not enter doesn't exist for them: every refusal here is a 404. Locks are taken in
the order of apps.clans.access, with the room after the clan.
"""

from apps.chat.models import ChatMessage, ChatRoom
from apps.clans.models import ClanMembership
from apps.clans.permissions import roles_from
from apps.tracker.selectors import MAX_ID
from common.errors import RuleViolation


def room_not_found() -> RuleViolation:
    """Also for outsiders: a clan's rooms are its members' business."""
    return RuleViolation("room_not_found", "Room not found.", status=404)


def message_not_found() -> RuleViolation:
    return RuleViolation("message_not_found", "Message not found.", status=404)


def can_enter(room: ChatRoom, membership: ClanMembership | None) -> bool:
    return membership is not None and membership.role in roles_from(room.min_role)


def open_room(room_id: int, viewer, *, lock: bool = False) -> tuple[ChatRoom, ClanMembership]:
    """An open room the viewer may enter, with its clan, and the viewer's place in that clan."""
    rooms = ChatRoom.objects.select_related("clan").filter(pk=room_id, archived_at__isnull=True)
    if lock:
        rooms = rooms.select_for_update(of=("self",), no_key=True)
    room = rooms.first() if 0 < room_id <= MAX_ID else None
    if room is None:
        raise room_not_found()
    # After the lock, so that somebody kicked while we waited is refused.
    membership = ClanMembership.objects.filter(clan=room.clan_id, user=viewer).first()
    if not can_enter(room, membership):
        raise room_not_found()
    return room, membership


def message_in(room: ChatRoom, message_id: int) -> ChatMessage:
    message = room.messages.filter(pk=message_id).first() if 0 < message_id <= MAX_ID else None
    if message is None:
        raise message_not_found()
    return message


def open_message(message_id: int, viewer) -> tuple[ChatMessage, ChatRoom, ClanMembership]:
    """A message in a room the viewer may enter, deleted or not."""
    message = (
        ChatMessage.objects.filter(pk=message_id).first() if 0 < message_id <= MAX_ID else None
    )
    if message is None:
        raise message_not_found()
    try:
        room, membership = open_room(message.room_id, viewer)
    except RuleViolation:
        raise message_not_found() from None
    return message, room, membership
