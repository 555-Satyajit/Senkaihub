"""Who won. Pure rules first, then the services that save what they say."""

from collections.abc import Iterable

from apps.clans.models import Clan
from apps.wars.models import War, WarMatch

Result = WarMatch.Result


def match_result(duels: Iterable[str], *, is_bye: bool, a_gone: bool, b_gone: bool) -> str:
    """The clan that won more duels wins. One that disbanded after matching loses."""
    if is_bye:
        return Result.BYE
    if a_gone != b_gone:
        return Result.B if a_gone else Result.A
    if a_gone:
        return Result.DRAW
    duels = list(duels)
    lead = duels.count(Result.A) - duels.count(Result.B)
    if lead == 0:
        return Result.DRAW
    return Result.A if lead > 0 else Result.B


def settle_matches(war: War) -> None:
    """Save every match's result as the war is published. The caller has locked the war."""
    for match in war.matches.select_related("clan_a", "clan_b"):
        # Remembered, so that a clan that disbands later keeps the result it earned.
        match.a_gone = match.clan_a.status == Clan.Status.DISBANDED
        match.b_gone = match.clan_b is not None and match.clan_b.status == Clan.Status.DISBANDED
        match.result = match_result(
            [], is_bye=match.is_bye, a_gone=match.a_gone, b_gone=match.b_gone
        )
        match.save(update_fields=["a_gone", "b_gone", "result"])
