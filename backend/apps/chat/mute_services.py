"""Keeping a member from sending for a while. The mute is on the membership: somebody who leaves
and joins again is free of it. To keep them out, ban them."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.clans import access
from apps.clans.models import ClanMembership


def _set_mute(actor, slug: str, username: str, until) -> ClanMembership:
    with transaction.atomic():
        clan, membership = access.lock_clan_to_manage(slug, actor, "kick_members")
        target = access.target_member(clan, membership, username)
        target.muted_until = until
        target.save(update_fields=["muted_until"])
    return target


def mute_member(actor, slug: str, username: str, *, hours: int) -> ClanMembership:
    """Counts from now, also for somebody who is muted already."""
    return _set_mute(actor, slug, username, timezone.now() + timedelta(hours=hours))


def unmute_member(actor, slug: str, username: str) -> None:
    _set_mute(actor, slug, username, None)
