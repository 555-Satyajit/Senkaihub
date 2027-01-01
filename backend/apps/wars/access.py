"""Finds the war somebody is asking about and the clan they act for.

Locks are always taken in this order: the war, then clans by id, then posts by id, then entries.
Taking somebody out of a clan locks the clan without the war and never asks for the war after
that, so it can't deadlock with a step of the war.
"""

from datetime import datetime

from django.utils import timezone

from apps.clans import access
from apps.clans.models import Clan, ClanMembership
from apps.clans.selectors import membership_of
from apps.wars import calendar
from apps.wars.models import War
from common.errors import RuleViolation

MANAGE_WAR = "manage_war"


def no_current_war() -> RuleViolation:
    return RuleViolation("no_current_war", "There's no clan war right now.", status=404)


def current_war(*, lock: bool = False) -> War | None:
    """This week's war, or the last one until a week after its results."""
    wars = War.objects.select_for_update(of=("self",)) if lock else War.objects
    return (
        wars.filter(results_at__gt=timezone.now() - calendar.slot_length())
        .select_related("season", "theme")
        .order_by("-starts_at")
        .first()
    )


def lock_current_war() -> War:
    war = current_war(lock=True)
    if war is None:
        raise no_current_war()
    return war


def is_open(war: War, status: str, closes_at: datetime) -> bool:
    """Whether this phase still takes changes. The time decides: the task that moves the status
    runs only every few minutes."""
    return war.status == status and timezone.now() < closes_at


def registration_is_open(war: War) -> bool:
    return is_open(war, War.Status.REGISTRATION, war.registration_closes_at)


def lock_own_clan(user, permission: str | None = None) -> tuple[Clan, ClanMembership]:
    """Lock the user's own clan for a change, and check that it isn't suspended.

    Call it after locking the war. Without a clan, the answer is the same as for a wrong role.
    """
    membership = membership_of(user)
    if membership is None:
        raise access.insufficient_role()
    clan, membership = access.lock_visible_clan(membership.clan.slug, user)
    if permission is None:
        access.require_member(membership)
    else:
        access.require_permission(membership, permission)
    access.require_active(clan)
    return clan, membership
