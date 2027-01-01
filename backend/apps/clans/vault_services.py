"""Opening and archiving spoiler vaults. Each service locks the clan first."""

from django.db import transaction
from django.utils import timezone

from apps.clans import access
from apps.clans.models import Clan, ClanVault
from apps.clans.vault_access import open_vault, vault_not_found
from apps.tracker.selectors import get_series, series_not_found
from common.errors import RuleViolation


def _lock_clan(slug: str, actor) -> Clan:
    """Like access.lock_clan_to_manage, but outsiders learn nothing about a clan's vaults."""
    clan, membership = access.lock_visible_clan(slug, actor)
    if membership is None:
        raise vault_not_found()
    access.require_permission(membership, "manage_vaults")
    access.require_active(clan)
    return clan


def create_vault(actor, slug: str, series_id: int) -> ClanVault:
    with transaction.atomic():
        clan = _lock_clan(slug, actor)
        series = get_series(series_id)
        if not series.is_active:
            raise series_not_found()
        # The lock keeps a second one from slipping in; the constraint stands behind it.
        if ClanVault.objects.filter(clan=clan, series=series, archived_at__isnull=True).exists():
            raise RuleViolation(
                "vault_exists", "Your clan already has a vault for this series.", status=409
            )
        return ClanVault.objects.create(clan=clan, series=series, created_by=actor)


def archive_vault(actor, slug: str, vault_id: int) -> None:
    """Close the vault for good. Its posts are kept, for their authors only."""
    with transaction.atomic():
        clan = _lock_clan(slug, actor)
        vault = open_vault(vault_id, actor)
        if vault.clan_id != clan.pk:
            raise vault_not_found()
        ClanVault.objects.filter(pk=vault.pk).update(archived_at=timezone.now())
