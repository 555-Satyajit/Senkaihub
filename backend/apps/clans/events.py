from apps.clans.models import Clan, ClanEvent


def record_event(
    clan: Clan, kind: str, *, actor=None, target=None, details: dict | None = None
) -> ClanEvent:
    """Add a line to the clan's history. Call it inside the transaction that made the change."""
    return ClanEvent.objects.create(
        clan=clan, kind=kind, actor=actor, target=target, details=details or {}
    )
