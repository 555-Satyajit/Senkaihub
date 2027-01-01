"""Finds a spoiler vault for the person asking. Imports no posts, so that posting can use it."""

from apps.clans.models import ClanVault
from apps.tracker.selectors import MAX_ID
from common.errors import RuleViolation


def vault_not_found() -> RuleViolation:
    """Also for outsiders: a clan's vaults are its members' business."""
    return RuleViolation("vault_not_found", "Vault not found.", status=404)


def open_vault(vault_id: int, viewer) -> ClanVault:
    """An open vault of the viewer's own clan, with its clan and series."""
    vault = (
        ClanVault.objects.select_related("clan", "series")
        .filter(pk=vault_id, archived_at__isnull=True, clan__memberships__user=viewer)
        .first()
        if 0 < vault_id <= MAX_ID
        else None
    )
    if vault is None:
        raise vault_not_found()
    return vault
