"""Finds the war somebody is asking about and the clan they act for.

Locks are always taken in this order: the war, its season, clans by id, posts by id, then entries.
Taking somebody out of a clan locks the clan without the war and never asks for the war after
that, so it can't deadlock with a step of the war.
"""

from datetime import datetime

from django.db.models import Q
from django.utils import timezone

from apps.clans import access
from apps.clans.models import Clan, ClanMembership
from apps.clans.selectors import membership_of
from apps.posts.models import Post
from apps.wars import calendar
from apps.wars.models import War, WarMatch
from common.errors import RuleViolation

MANAGE_WAR = "manage_war"


def no_current_war() -> RuleViolation:
    return RuleViolation("no_current_war", "There's no clan war right now.", status=404)


def not_eligible(message: str) -> RuleViolation:
    return RuleViolation("not_eligible", message, status=403)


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


def lock_posts(war: War) -> None:
    """Lock the war's drawings before changing any entry, like somebody who deletes a post. The
    caller locked the war and its clans."""
    posts = Post.objects.select_for_update(of=("self",)).filter(war_entry__war=war)
    list(posts.order_by("pk").values_list("pk", flat=True))


def is_open(war: War, status: str, closes_at: datetime) -> bool:
    """Whether this phase still takes changes. The time decides: the task that moves the status
    runs only every few minutes."""
    return war.status == status and timezone.now() < closes_at


def registration_is_open(war: War) -> bool:
    return is_open(war, War.Status.REGISTRATION, war.registration_closes_at)


def submissions_are_open(war: War) -> bool:
    return is_open(war, War.Status.SUBMISSION, war.submissions_close_at)


def match_of_clan(war: War, clan_id: int) -> WarMatch | None:
    return war.matches.filter(Q(clan_a=clan_id) | Q(clan_b=clan_id)).first()


def lock_own_clan(user, permission: str | None = None) -> tuple[Clan, ClanMembership]:
    """Lock the user's own clan for a change, and check that it isn't suspended.

    Call it after locking the war. With no clan and no `permission` the answer is `not_eligible`.
    """
    membership = membership_of(user)
    if membership is None:
        raise (
            access.insufficient_role()
            if permission
            else not_eligible("You need to be in a clan to enter.")
        )
    clan, membership = access.lock_visible_clan(membership.clan.slug, user)
    if permission is None:
        access.require_member(membership)
    else:
        access.require_permission(membership, permission)
    access.require_active(clan)
    return clan, membership
