"""What admins do about a bad clan. Each action locks the clan and leaves a line in its history.

The history says what happened, never which admin did it (selectors.list_events).
"""

from django.db import transaction
from django.db.models import Q

from apps.clans import access
from apps.clans.events import record_event
from apps.clans.models import Clan, ClanEvent
from apps.clans.services import (
    IMAGES,
    check_name_free,
    release_expired_names,
    same_name,
    set_image,
)
from apps.posts.apex_services import invalidate_spotlight_cache, rename_credited_clan
from apps.posts.services import bump_gallery_cache_version
from common.errors import RuleViolation


def _lock(clan_id: int) -> Clan:
    clan = Clan.objects.select_for_update().filter(pk=clan_id).first()
    if clan is None or clan.status == Clan.Status.DISBANDED:
        raise access.clan_not_found()
    return clan


def _refresh_posts() -> None:
    # Cached gallery pages and the spotlight show the clan's name and crest on its posts.
    transaction.on_commit(invalidate_spotlight_cache, robust=True)
    transaction.on_commit(bump_gallery_cache_version, robust=True)


def _set_status(clan_id: int, *, old: str, new: str, kind: str, by) -> bool:
    with transaction.atomic():
        clan = _lock(clan_id)
        if clan.status != old:
            return False
        clan.status = new
        clan.save(update_fields=["status", "updated_at"])
        record_event(clan, kind, actor=by)
        _refresh_posts()
    return True


def suspend_clan(clan_id: int, *, by) -> bool:
    """Hide the clan from everyone but its members, who can only look. False if it already was."""
    return _set_status(
        clan_id,
        old=Clan.Status.ACTIVE,
        new=Clan.Status.SUSPENDED,
        kind=ClanEvent.Kind.SUSPENDED,
        by=by,
    )


def unsuspend_clan(clan_id: int, *, by) -> bool:
    return _set_status(
        clan_id,
        old=Clan.Status.SUSPENDED,
        new=Clan.Status.ACTIVE,
        kind=ClanEvent.Kind.UNSUSPENDED,
        by=by,
    )


def _neutral_name(clan: Clan) -> str:
    """`Clan {id}`, or the next free one when somebody has taken that name."""
    name, number = f"Clan {clan.pk}", 1
    while True:
        release_expired_names(Q(same_name(name)))
        try:
            check_name_free(name, clan=clan)
        except RuleViolation:
            number += 1
            name = f"Clan {clan.pk}-{number}"
        else:
            return name


def reset_name(clan_id: int, *, by) -> str:
    """Replace an unacceptable name and return the new one. The slug and tag never change."""
    with transaction.atomic():
        clan = _lock(clan_id)
        clan.name = _neutral_name(clan)
        clan.save(update_fields=["name", "updated_at"])
        # Without the old name: members can read this.
        record_event(clan, ClanEvent.Kind.NAME_RESET, actor=by)
        rename_credited_clan(clan)
        _refresh_posts()
    return clan.name


def clear_images(clan_id: int, *, by) -> bool:
    """Remove the crest and banner, files included. False if there were none."""
    with transaction.atomic():
        clan = _lock(clan_id)
        cleared = [image for image in IMAGES if set_image(clan, image, None, uploader=None)]
        if not cleared:
            return False
        columns = [f"{image}_{part}" for image in cleared for part in ("url", "upload")]
        clan.save(update_fields=[*columns, "updated_at"])
        record_event(clan, ClanEvent.Kind.IMAGES_CLEARED, actor=by, details={"fields": cleared})
        _refresh_posts()
    return True
