"""Sending, deleting and reading messages."""

import logging
import unicodedata
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from apps.chat.access import message_in, open_message, open_room
from apps.chat.events import announce_deleted, announce_message
from apps.chat.models import ChatMessage, ChatMessageReport, ChatReadState, ChatRoom
from apps.clans import access
from apps.clans.models import ClanMembership
from apps.clans.permissions import outranks
from apps.notifications.models import Notification
from apps.notifications.services import notify
from common.errors import RuleViolation

logger = logging.getLogger(__name__)

BODY_MAX = 1000


def _clean_body(value: str) -> str:
    """Exactly what was typed, trimmed. It is only ever shown as text, so `a<b` stays."""
    body = value.replace("\x00", "").strip()  # Postgres refuses NUL characters
    # Only characters that don't show, such as a zero-width space, are as good as nothing.
    if not any(unicodedata.category(ch)[0] not in "CZ" for ch in body):
        raise RuleViolation("validation_error", "Write something.", status=422, field="body")
    if len(body) > BODY_MAX:
        raise RuleViolation(
            "validation_error", f"Use at most {BODY_MAX} characters.", status=422, field="body"
        )
    return body


def _check_may_send(room: ChatRoom, membership: ClanMembership) -> None:
    access.require_active(room.clan)
    if access.active_mute(membership) is not None:
        raise RuleViolation("muted", "You can't send messages right now.", status=403)


def _check_rate(user) -> None:
    """A window of a few seconds, started by its first message. Open while Valkey is down."""
    key, window = f"chat:rate:{user.pk}", settings.CHAT_RATE_WINDOW_SECONDS
    try:
        if cache.add(key, 1, timeout=window):
            return
        count = cache.incr(key)
    except ValueError:  # the window ended between add() and incr()
        return
    except Exception:
        logger.warning("Skipped the chat rate limit: the cache is down")
        return
    if count > settings.CHAT_RATE_MESSAGES:
        raise RuleViolation("slow_down", "You're sending messages too fast.", status=429)


def _sent_before(room: ChatRoom, author, client_id: UUID) -> ChatMessage | None:
    message = ChatMessage.objects.filter(author=author, client_id=client_id).first()
    if message is not None and message.room_id != room.pk:
        # Says nothing about the other room, which the author may not be able to enter any more.
        raise RuleViolation("client_id_used", "Send this as a new message.", status=409)
    return message


def send_message(
    author, room_id: int, *, body: str, client_id: UUID, reply_to: int | None = None
) -> ChatMessage:
    """Save a message once, however often the browser tries.

    A retry of a saved message returns it even to somebody who was muted in the meantime.
    """
    room, membership = open_room(room_id, author)
    if (sent := _sent_before(room, author, client_id)) is not None:
        return sent
    _check_may_send(room, membership)
    body = _clean_body(body)
    quoted = message_in(room, reply_to) if reply_to is not None else None
    _check_rate(author)
    try:
        with transaction.atomic():
            # Ids are handed out at the insert but seen at the commit. With the room locked they
            # become visible in order, so paging with `after` can't skip one.
            room, membership = open_room(room_id, author, lock=True)
            if (sent := _sent_before(room, author, client_id)) is not None:
                return sent
            _check_may_send(room, membership)
            message = ChatMessage.objects.create(
                room=room, author=author, body=body, client_id=client_id, reply_to=quoted
            )
            announce_message(message)
            return message
    except IntegrityError:
        # The same id at the same moment in another room, or the quoted message was just erased
        # together with its author's account.
        if _sent_before(room, author, client_id) is not None:
            return _sent_before(room, author, client_id)
        raise RuleViolation("message_not_found", "Message not found.", status=404) from None


def _check_may_moderate(room: ChatRoom, membership: ClanMembership, author_id: int) -> None:
    access.require_permission(membership, "moderate_content")
    access.require_active(room.clan)
    author = ClanMembership.objects.filter(clan=room.clan_id, user=author_id).first()
    # Somebody who has left the clan has no role to protect.
    if author is not None and not outranks(membership.role, author.role):
        raise access.insufficient_role()


def _delete(message_id: int, *, by) -> bool:
    with transaction.atomic():
        message = ChatMessage.objects.select_for_update(no_key=True).filter(pk=message_id).first()
        if message is None or message.deleted_at is not None:
            return False
        message.deleted_at = timezone.now()
        message.deleted_by = by
        message.save(update_fields=["deleted_at", "deleted_by"])
        announce_deleted(message)
    return True


def delete_message(actor, message_id: int) -> None:
    """Hide a message's text from everyone. Deleting it twice is fine."""
    message, room, membership = open_message(message_id, actor)
    if message.author_id != actor.pk:
        _check_may_moderate(room, membership, message.author_id)
    _delete(message.pk, by=actor)


def delete_message_as_admin(message_id: int, *, by, reason: str) -> bool:
    """For the SenkaiHub admin. The author is told why. False if it was deleted already."""
    with transaction.atomic():
        if not _delete(message_id, by=by):
            return False
        notify(
            ChatMessage.objects.filter(pk=message_id).values_list("author", flat=True),
            Notification.Kind.CONTENT_REMOVED,
            data={"about": "message", "reason": reason},
            dedupe_key=f"removed:message:{message_id}",
        )
    return True


def mark_read(user, room_id: int, message_id: int) -> None:
    """Remember that the user has read the room up to this message. Never moves backwards."""
    room, _ = open_room(room_id, user)
    message = message_in(room, message_id)
    ChatReadState.objects.bulk_create([ChatReadState(room=room, user=user)], ignore_conflicts=True)
    ChatReadState.objects.filter(room=room, user=user, last_read_id__lt=message.pk).update(
        last_read_id=message.pk
    )


def erase_deleted_messages() -> int:
    """Erase the text of messages deleted long enough ago, unless a report on one is open."""
    cutoff = timezone.now() - timedelta(days=settings.CHAT_DELETED_TEXT_DAYS)
    open_reports = ChatMessageReport.objects.filter(
        message=OuterRef("pk"), status=ChatMessageReport.Status.OPEN
    )
    messages = ChatMessage.objects.filter(~Exists(open_reports), deleted_at__lte=cutoff)
    return messages.exclude(body="").update(body="")
