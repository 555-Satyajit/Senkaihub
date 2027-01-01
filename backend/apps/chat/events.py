"""Telling open tabs about messages.

Who hears of it and what it says are read after the commit, not taken from the request. So a room
restricted or a message deleted in the meantime is treated as it is now.
"""

import logging

from django.db import transaction

from apps.chat.models import ChatMessage, ChatRoom
from apps.chat.schemas import ChatMessageOut
from apps.chat.selectors import message_out, with_details
from apps.clans.models import ClanMembership, ClanRole
from apps.clans.permissions import roles_from
from apps.realtime.publisher import clan_channel, publish_many, user_channel

logger = logging.getLogger(__name__)


def announce_message(message: ChatMessage) -> None:
    transaction.on_commit(lambda: _announce_message(message.pk), robust=True)


def announce_deleted(message: ChatMessage) -> None:
    data = {"id": message.pk, "room_id": message.room_id}
    transaction.on_commit(lambda: _publish(message.room_id, "chat.deleted", data), robust=True)


def _announce_message(message_id: int) -> None:
    message = with_details(ChatMessage.objects.filter(pk=message_id)).first()
    if message is not None:
        out = ChatMessageOut.model_validate(message_out(message))
        _publish(message.room_id, "chat.message", out.model_dump(mode="json"))


def _publish(room_id: int, type: str, data: dict) -> None:
    room = ChatRoom.objects.filter(pk=room_id, archived_at__isnull=True).first()
    if room is not None:
        publish_many(_channels(room), type, data)


def _channels(room: ChatRoom) -> list[str]:
    if room.min_role == ClanRole.MEMBER:
        return [clan_channel(room.clan_id)]
    # Never the clan's channel: everybody in the clan listens there.
    allowed = ClanMembership.objects.filter(clan=room.clan_id, role__in=roles_from(room.min_role))
    return [user_channel(user_id) for user_id in allowed.values_list("user_id", flat=True)]
