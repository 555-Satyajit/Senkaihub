"""Deleting one's own account: asking for it, and changing one's mind."""

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.clans.access import lock_user
from apps.clans.models import Clan, ClanMembership, ClanRole
from apps.users.models import User
from apps.users.session_services import sign_out_everywhere
from common.errors import RuleViolation


def request_deletion(user: User, *, confirm_username: str) -> None:
    """Hide the account at once and sign its owner out everywhere.

    Everything else stays as it is, so that keeping the account brings all of it back. That
    includes their place in their clan, where nobody sees them meanwhile.
    """
    if confirm_username.strip() != user.username:
        raise RuleViolation(
            "username_mismatch", "Type your username exactly as shown.", field="confirm_username"
        )
    with transaction.atomic():
        _check_leads_no_clan(user)
        user = lock_user(user)
        if user.deletion_requested_at is None:
            user.deletion_requested_at = timezone.now()
            user.save(update_fields=["deletion_requested_at"])
        sign_out_everywhere(user)


def _check_leads_no_clan(user: User) -> None:
    """With the clan locked first, as in every change of its leader, so that nobody is handed a
    clan at this very moment. The leader of a suspended clan can do neither, so they may go."""
    clan_id = ClanMembership.objects.filter(user=user).values_list("clan_id", flat=True).first()
    if clan_id is None:
        return
    clan = Clan.objects.select_for_update().get(pk=clan_id)
    leads = ClanMembership.objects.filter(clan=clan, user=user, role=ClanRole.LEADER).exists()
    if leads and clan.status == Clan.Status.ACTIVE:
        raise RuleViolation(
            "leads_a_clan",
            f"You lead {clan.name}. Hand it to another member or disband it first.",
            status=409,
        )


def keep_account(user: User) -> User:
    """Call the deletion off. Twice is fine. It never unlocks an account (`is_active`)."""
    with transaction.atomic():
        user = lock_user(user)
        if user.deletion_requested_at is None:
            return user
        if timezone.now() >= user.erased_from:
            raise RuleViolation(
                "deletion_final",
                f"The {settings.ACCOUNT_DELETION_DAYS} days to keep this account are over.",
                status=409,
            )
        user.deletion_requested_at = None
        user.save(update_fields=["deletion_requested_at"])
    return user
