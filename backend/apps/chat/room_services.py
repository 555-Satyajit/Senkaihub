"""Making, changing and archiving rooms. Each service locks the clan first."""

import re

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.chat.access import open_room, room_not_found
from apps.chat.models import ChatRoom
from apps.clans import access
from apps.clans.models import Clan, ClanMembership, ClanRole
from apps.clans.permissions import roles_from
from apps.clans.text import clean_line
from common.blocklist import contains_blocked_term
from common.errors import RuleViolation

MAIN_ROOM_NAME = "general"
NAME_RE = re.compile(r"[a-z0-9-]{2,30}")
DESCRIPTION_MAX = 160


def _clean_name(value: str) -> str:
    name = value.strip()
    if not NAME_RE.fullmatch(name):
        raise RuleViolation(
            "invalid_name", "Use 2-30 lowercase letters, numbers or hyphens.", field="name"
        )
    if contains_blocked_term(name):
        raise RuleViolation("not_allowed", "That text is not allowed.", field="name")
    return name


def _clean_description(value: str) -> str:
    return clean_line(value, field="description", max_length=DESCRIPTION_MAX)


def _check_min_role(min_role: str, membership: ClanMembership) -> None:
    """Nobody can make a room that they couldn't enter themselves."""
    if membership.role not in roles_from(min_role):
        raise access.insufficient_role()


def _check_name_free(clan: Clan, name: str, *, besides: ChatRoom | None = None) -> None:
    rooms = ChatRoom.objects.filter(clan=clan, name=name, archived_at__isnull=True)
    if besides is not None:
        rooms = rooms.exclude(pk=besides.pk)
    if rooms.exists():
        raise RuleViolation(
            "room_exists", "There is already a room with that name.", status=409, field="name"
        )


def _main_room_rule() -> RuleViolation:
    return RuleViolation("main_room", "The main room always stays open to the whole clan.")


def create_main_room(clan: Clan, *, by=None) -> ChatRoom:
    """Part of creating a clan, in the same transaction."""
    return ChatRoom.objects.create(clan=clan, name=MAIN_ROOM_NAME, is_main=True, created_by=by)


def create_room(
    actor, slug: str, *, name: str, description: str = "", min_role: str = ClanRole.MEMBER
) -> ChatRoom:
    with transaction.atomic():
        clan, membership = access.lock_visible_clan(slug, actor)
        if membership is None:
            raise room_not_found()
        access.require_permission(membership, "manage_rooms")
        access.require_active(clan)
        name, description = _clean_name(name), _clean_description(description)
        _check_min_role(min_role, membership)
        _check_name_free(clan, name)
        extra = ChatRoom.objects.filter(clan=clan, is_main=False, archived_at__isnull=True)
        if extra.count() >= settings.CHAT_MAX_EXTRA_ROOMS:
            raise RuleViolation(
                "too_many_rooms", "Your clan has as many rooms as it can.", status=409
            )
        return ChatRoom.objects.create(
            clan=clan, name=name, description=description, min_role=min_role, created_by=actor
        )


def _lock_room_to_manage(actor, room_id: int) -> tuple[ChatRoom, ClanMembership]:
    room, _ = open_room(room_id, actor)
    Clan.objects.select_for_update().get(pk=room.clan_id)
    # Again, now that neither the room nor anybody's role can change.
    room, membership = open_room(room_id, actor, lock=True)
    access.require_permission(membership, "manage_rooms")
    access.require_active(room.clan)
    return room, membership


def update_room(actor, room_id: int, **fields) -> ChatRoom:
    """Apply a partial edit: only the keys in `fields` change."""
    with transaction.atomic():
        room, membership = _lock_room_to_manage(actor, room_id)
        if "name" in fields:
            room.name = _clean_name(fields["name"])
            _check_name_free(room.clan, room.name, besides=room)
        if "description" in fields:
            room.description = _clean_description(fields["description"])
        if "min_role" in fields:
            if room.is_main and fields["min_role"] != ClanRole.MEMBER:
                raise _main_room_rule()
            _check_min_role(fields["min_role"], membership)
            room.min_role = fields["min_role"]
        if fields:
            room.save(update_fields=list(fields))
    return room


def archive_room(actor, room_id: int) -> None:
    """Close the room for good. Its name is free again; nobody can read it any more."""
    with transaction.atomic():
        room, _ = _lock_room_to_manage(actor, room_id)
        if room.is_main:
            raise _main_room_rule()
        room.archived_at = timezone.now()
        room.save(update_fields=["archived_at"])
