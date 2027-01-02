"""What members see of their clan's chat. The text of a deleted message never leaves here."""

from django.db.models import F, IntegerField, OuterRef, QuerySet, Subquery, Value
from django.db.models.functions import Coalesce

from apps.chat.access import open_room, room_not_found
from apps.chat.models import ChatMessage, ChatReadState, ChatRoom
from apps.clans import access
from apps.clans.models import ClanMembership
from apps.clans.permissions import ROLE_ORDER, roles_from
from apps.users.visibility import not_hidden_q
from common.errors import RuleViolation

UNREAD_MAX = 99
QUOTE_MAX = 140


class CountRows(Subquery):
    """How many rows a subquery returns. Unlike Count, it stops at the subquery's limit."""

    template = "(SELECT COUNT(*) FROM (%(subquery)s) counted)"
    output_field = IntegerField()


def with_details(messages: QuerySet[ChatMessage]) -> QuerySet[ChatMessage]:
    """Everything that message_out reads, in one query."""
    return messages.select_related("author", "reply_to__author")


def shown_messages() -> QuerySet[ChatMessage]:
    """Without those of an account that waits to be erased. Blocks are left to the browser."""
    return ChatMessage.objects.filter(not_hidden_q(None, "author"))


def _person(user) -> dict:
    return {
        "username": user.username,
        "display_name": user.display_name,
        "avatar_url": user.avatar_url,
    }


def _quote(message: ChatMessage) -> dict:
    deleted = message.deleted_at is not None
    return {
        "id": message.pk,
        "author": _person(message.author),
        "body": None if deleted else message.body[:QUOTE_MAX],
        "deleted": deleted,
    }


def _shows_quote(message: ChatMessage) -> bool:
    quoted = message.reply_to
    if quoted is None or message.deleted_at is not None:
        return False
    return quoted.author.deletion_requested_at is None


def message_out(message: ChatMessage) -> dict:
    """The same for every reader, so that one event can serve a whole room."""
    deleted = message.deleted_at is not None
    return {
        "id": message.pk,
        "room_id": message.room_id,
        "client_id": message.client_id,
        "author": _person(message.author),
        "body": None if deleted else message.body,
        "reply_to": _quote(message.reply_to) if _shows_quote(message) else None,
        "created_at": message.created_at,
        "deleted": deleted,
    }


def get_message_out(message: ChatMessage) -> dict:
    return message_out(with_details(ChatMessage.objects.filter(pk=message.pk)).get())


def _enterable(membership: ClanMembership) -> QuerySet[ChatRoom]:
    allowed = [role for role in ROLE_ORDER if membership.role in roles_from(role)]
    return ChatRoom.objects.filter(
        clan=membership.clan_id, min_role__in=allowed, archived_at__isnull=True
    )


def _rooms_out(rooms: QuerySet[ChatRoom], membership: ClanMembership) -> list[dict]:
    """The same number of queries for any number of rooms."""
    messages = shown_messages().filter(room=OuterRef("pk"))
    read_up_to = ChatReadState.objects.filter(room=OuterRef("pk"), user=membership.user_id)
    # Counted from joining, too: without a read state, or with one from an earlier stay.
    unread = (
        messages.filter(
            pk__gt=OuterRef("read_up_to"),
            created_at__gte=membership.joined_at,
            deleted_at__isnull=True,
        )
        .exclude(author=membership.user_id)
        .order_by()
        .values("pk")[:UNREAD_MAX]
    )
    found = list(
        rooms.annotate(
            read_up_to=Coalesce(Subquery(read_up_to.values("last_read_id")[:1]), Value(0)),
            last_id=Subquery(messages.order_by("-pk").values("pk")[:1]),
        )
        .annotate(unread_count=CountRows(unread))
        .order_by(F("is_main").desc(), "name")
    )
    last = with_details(ChatMessage.objects.filter(pk__in=[r.last_id for r in found if r.last_id]))
    by_room = {message.room_id: message for message in last}
    return [
        {
            "id": room.pk,
            "name": room.name,
            "description": room.description,
            "min_role": room.min_role,
            "is_main": room.is_main,
            "unread_count": room.unread_count,
            "last_message": message_out(by_room[room.pk]) if room.pk in by_room else None,
        }
        for room in found
    ]


def list_rooms(slug: str, viewer) -> dict:
    """The rooms the viewer may enter, the main one first, and whether they may send."""
    _, membership = access.visible_clan(slug, viewer)
    if membership is None:
        raise room_not_found()
    return {
        "rooms": _rooms_out(_enterable(membership), membership),
        "muted_until": access.active_mute(membership),
    }


def room_out(room: ChatRoom, viewer) -> dict:
    _, membership = open_room(room.pk, viewer)
    return _rooms_out(ChatRoom.objects.filter(pk=room.pk), membership)[0]


def list_messages(
    room_id: int, viewer, *, before: int | None, after: int | None, limit: int
) -> dict:
    """One page, oldest first: the newest messages, those before one, or those after one."""
    if before is not None and after is not None:
        raise RuleViolation("validation_error", "Send either before or after.", status=422)
    room, _ = open_room(room_id, viewer)
    messages = with_details(shown_messages().filter(room=room))
    if after is not None:
        rows = list(messages.filter(pk__gt=after).order_by("pk")[: limit + 1])
        page = rows[:limit]
    else:
        if before is not None:
            messages = messages.filter(pk__lt=before)
        rows = list(messages.order_by("-pk")[: limit + 1])
        page = rows[:limit][::-1]
    return {"items": [message_out(message) for message in page], "has_more": len(rows) > limit}
