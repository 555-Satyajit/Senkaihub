"""Finds a clan for the person asking and checks what they may do in it.

Locks are always taken in this order: the clan row, then the user row, then application rows by
id. Every service that changes members, roles or applications starts here, so they can't deadlock.
"""

from django.contrib.auth import get_user_model

from apps.clans.models import Clan, ClanMembership
from apps.clans.permissions import has_permission
from common.errors import RuleViolation


def clan_not_found() -> RuleViolation:
    return RuleViolation("clan_not_found", "Clan not found.", status=404)


def already_in_clan() -> RuleViolation:
    return RuleViolation("already_in_clan", "You're already in a clan.", status=409)


def application_not_found() -> RuleViolation:
    return RuleViolation("application_not_found", "Application not found.", status=404)


def _by_slug(slug: str, *, lock: bool) -> Clan:
    if "\x00" in slug:  # Postgres refuses NUL characters
        raise clan_not_found()
    clans = Clan.objects.select_for_update() if lock else Clan.objects
    # A disbanded clan can share its slug with a newer one once its names are released.
    clan = clans.filter(slug=slug).exclude(status=Clan.Status.DISBANDED).first()
    if clan is None:
        raise clan_not_found()
    return clan


def lock_clan(slug: str) -> Clan:
    """Lock the clan, suspended or not, for someone settling their own side of things."""
    return _by_slug(slug, lock=True)


def _find(slug: str, viewer, *, lock: bool) -> tuple[Clan, ClanMembership | None]:
    clan = _by_slug(slug, lock=lock)
    membership = None
    if viewer is not None and viewer.is_authenticated:
        membership = ClanMembership.objects.filter(clan=clan, user=viewer).first()
    if clan.status == Clan.Status.SUSPENDED and membership is None:
        raise clan_not_found()
    return clan, membership


def visible_clan(slug: str, viewer) -> tuple[Clan, ClanMembership | None]:
    """The clan and the viewer's place in it. Disbanded clans are gone for everyone, suspended
    ones for everybody but their members."""
    return _find(slug, viewer, lock=False)


def lock_visible_clan(slug: str, viewer) -> tuple[Clan, ClanMembership | None]:
    """visible_clan, with the clan row locked for the rest of the transaction."""
    return _find(slug, viewer, lock=True)


def require_member(membership: ClanMembership | None) -> ClanMembership:
    if membership is None:
        raise RuleViolation("not_a_member", "You're not a member of this clan.", status=403)
    return membership


def require_permission(membership: ClanMembership | None, permission: str) -> ClanMembership:
    if not has_permission(require_member(membership).role, permission):
        raise insufficient_role()
    return membership


def require_reviewer(membership: ClanMembership | None) -> ClanMembership:
    """Like require_permission, but outsiders learn nothing about a clan's applications."""
    if membership is None:
        raise application_not_found()
    return require_permission(membership, "review_applications")


def insufficient_role() -> RuleViolation:
    return RuleViolation("insufficient_role", "Your role can't do that.", status=403)


def require_active(clan: Clan) -> None:
    """A suspended clan is read-only for its members."""
    if clan.status == Clan.Status.SUSPENDED:
        raise RuleViolation(
            "clan_suspended", "This clan is suspended and can't be changed.", status=403
        )


def lock_clan_to_manage(slug: str, actor, permission: str) -> tuple[Clan, ClanMembership]:
    """Lock the clan for a change by a member whose role allows it."""
    clan, membership = lock_visible_clan(slug, actor)
    require_permission(membership, permission)
    require_active(clan)
    return clan, membership


def lock_user(user):
    """Lock the user's row and return it freshly read.

    It serialises what one person does in several clans at once, which clan locks can't. no_key
    leaves other people's inserts that only reference this user alone.
    """
    return get_user_model().objects.select_for_update(no_key=True).get(pk=user.pk)
