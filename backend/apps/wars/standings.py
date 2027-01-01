"""The season's table of points and its awards, always rebuilt in full from match results.

The clan pages read from here, so this module must not import anything from apps.clans.
"""

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass, field

from django.conf import settings
from django.db.models import Count, Min, Q

from apps.flags.services import is_feature_enabled
from apps.wars.models import (
    ClanAward,
    ClanSeasonStanding,
    War,
    WarDuel,
    WarMatch,
    WarRegistration,
    WarSeason,
)

AWARDED_RANKS = 3


@dataclass(frozen=True)
class Place:
    vp: int
    rank: int


@dataclass
class _Score:
    counts: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    duels_won: int = 0

    @property
    def vp(self) -> int:
        return sum(points_for(outcome) * count for outcome, count in self.counts.items())


def points_for(outcome: str) -> int:
    return {
        "win": settings.WAR_VP_WIN,
        "draw": settings.WAR_VP_DRAW,
        "loss": settings.WAR_VP_LOSS,
        "bye": settings.WAR_VP_BYE,
    }[outcome]


def outcome_for(match: WarMatch, clan_id: int) -> str:
    """A published match from one clan's side: win, loss, draw or bye."""
    if match.result in (WarMatch.Result.DRAW, WarMatch.Result.BYE):
        return match.result
    won_by = match.clan_a_id if match.result == WarMatch.Result.A else match.clan_b_id
    return "win" if won_by == clan_id else "loss"


def with_duels_won(matches):
    """Matches with `won_a` and `won_b`, the duels that each side won."""
    return matches.annotate(
        won_a=Count("duels", filter=Q(duels__result=WarDuel.Result.A)),
        won_b=Count("duels", filter=Q(duels__result=WarDuel.Result.B)),
    )


def lock_season(season_id: int) -> WarSeason:
    """After the war, and before any clan."""
    return WarSeason.objects.select_for_update().get(pk=season_id)


def _scores(season: WarSeason) -> dict[int, _Score]:
    scores: dict[int, _Score] = defaultdict(_Score)
    matches = WarMatch.objects.filter(war__season=season, war__status=War.Status.PUBLISHED).exclude(
        result=WarMatch.Result.PENDING
    )
    for match in with_duels_won(matches):
        for clan_id, won in ((match.clan_a_id, match.won_a), (match.clan_b_id, match.won_b)):
            if clan_id is not None:
                scores[clan_id].counts[outcome_for(match, clan_id)] += 1
                scores[clan_id].duels_won += won
    return scores


def rebuild(season: WarSeason) -> None:
    """Replace the season's table. The caller has locked the season."""
    scores = _scores(season)
    registered = dict(
        WarRegistration.objects.filter(war__season=season)
        .values_list("clan_id")
        .annotate(first=Min("created_at"))
    )

    def order(clan_id: int) -> tuple:
        score = scores[clan_id]
        wins = score.counts["win"]
        return (-score.vp, -score.duels_won, -wins, registered[clan_id], clan_id)

    ClanSeasonStanding.objects.filter(season=season).delete()
    ClanSeasonStanding.objects.bulk_create(
        ClanSeasonStanding(
            season=season,
            clan_id=clan_id,
            rank=rank,
            vp=scores[clan_id].vp,
            wins=scores[clan_id].counts["win"],
            draws=scores[clan_id].counts["draw"],
            losses=scores[clan_id].counts["loss"],
            byes=scores[clan_id].counts["bye"],
            duels_won=scores[clan_id].duels_won,
        )
        for rank, clan_id in enumerate(sorted(scores, key=order), start=1)
    )
    if season.status == WarSeason.Status.FINISHED:
        give_awards(season)


def give_awards(season: WarSeason) -> None:
    """Give the season's awards to its top clans, or correct them. The season is locked."""
    top = ClanSeasonStanding.objects.filter(season=season, rank__lte=AWARDED_RANKS)
    ClanAward.objects.filter(season=season).delete()
    ClanAward.objects.bulk_create(
        ClanAward(season=season, clan_id=row.clan_id, rank=row.rank) for row in top
    )


def points_of(season: WarSeason) -> dict[int, int]:
    """Every clan's points, for pairing clans of similar strength."""
    return dict(ClanSeasonStanding.objects.filter(season=season).values_list("clan_id", "vp"))


def places_of(clan_ids: Collection[int]) -> dict[int, Place]:
    """Points and rank in the running season, in one query. Clans without a result are missing."""
    if not clan_ids or not is_feature_enabled("clans.wars"):
        return {}
    rows = ClanSeasonStanding.objects.filter(
        season__status=WarSeason.Status.ACTIVE, clan__in=clan_ids
    )
    return {row.clan_id: Place(vp=row.vp, rank=row.rank) for row in rows}


def awards_of(clan_id: int) -> list[dict]:
    """The clan's awards, newest first."""
    if not is_feature_enabled("clans.wars"):
        return []
    awards = ClanAward.objects.filter(clan=clan_id).order_by("-season__number")
    rows = awards.values_list("season__number", "rank")
    return [{"season": number, "rank": rank} for number, rank in rows]
