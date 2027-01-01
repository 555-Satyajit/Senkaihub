"""Putting a clan into this week's war and taking it out again."""

from django.conf import settings
from django.db import transaction

from apps.clans.models import ClanMembership
from apps.wars import access
from apps.wars.models import War, WarRegistration
from common.errors import RuleViolation


def _lock_open_registration() -> War:
    war = access.lock_current_war()
    if not access.registration_is_open(war):
        raise RuleViolation(
            "registration_closed", "Registration for this war is closed.", status=409
        )
    return war


def register_clan(user) -> None:
    with transaction.atomic():
        war = _lock_open_registration()
        clan, _ = access.lock_own_clan(user, access.MANAGE_WAR)
        if ClanMembership.objects.filter(clan=clan).count() < settings.WAR_MIN_MEMBERS:
            raise RuleViolation(
                "not_enough_members",
                f"A clan needs at least {settings.WAR_MIN_MEMBERS} members to enter a war.",
                status=409,
            )
        # Exact: everyone who registers holds the lock on the war.
        if WarRegistration.objects.filter(war=war, clan=clan).exists():
            raise RuleViolation(
                "already_registered", "Your clan is already registered.", status=409
            )
        WarRegistration.objects.create(war=war, clan=clan, registered_by=user)


def withdraw_clan(user) -> None:
    """Take the clan out again. Nothing happens if it wasn't registered."""
    with transaction.atomic():
        war = _lock_open_registration()
        clan, _ = access.lock_own_clan(user, access.MANAGE_WAR)
        WarRegistration.objects.filter(war=war, clan=clan).delete()
