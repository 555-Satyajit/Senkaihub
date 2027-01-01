"""Who fights whom. Pure functions, except for reading earlier matches."""

from collections.abc import Collection, Mapping
from random import SystemRandom

from apps.wars.models import War, WarMatch

Pair = tuple[int, int]


def rank_clans(clan_ids: Collection[int], points: Mapping[int, int]) -> list[int]:
    """Most points first, in random order among equals."""
    shuffled = list(clan_ids)
    SystemRandom().shuffle(shuffled)
    return sorted(shuffled, key=lambda clan_id: -points.get(clan_id, 0))


def take_bye(ranked: list[int], byes: Collection[int]) -> int | None:
    """Remove and return the clan that sits out: the lowest without a bye this season.

    None with an even number of clans. When all of them had one, it is simply the lowest.
    """
    if len(ranked) % 2 == 0:
        return None
    chosen = next((clan_id for clan_id in reversed(ranked) if clan_id not in byes), ranked[-1])
    ranked.remove(chosen)
    return chosen


def pair_neighbours(ranked: list[int], last_opponents: Mapping[int, int]) -> list[Pair]:
    """Pair clans of similar rank, without repeating last week's match unless there's no choice."""
    waiting, pairs = list(ranked), []
    while waiting:
        first = waiting.pop(0)
        other = next((c for c in waiting if c != last_opponents.get(first)), None)
        if other is not None:
            waiting.remove(other)
            pairs.append((first, other))
            continue
        # Only these two are left and they met last week. Swapping with the pair before them
        # always helps, because each clan had just one opponent.
        other = waiting.pop()
        if pairs:
            third, fourth = pairs.pop()
            pairs += [(third, first), (fourth, other)]
        else:
            pairs.append((first, other))
    return pairs


def clans_with_bye(war: War) -> set[int]:
    """Clans that already sat out a war of this season."""
    matches = WarMatch.objects.filter(war__season=war.season_id, clan_b__isnull=True)
    return set(matches.exclude(war__status=War.Status.CANCELLED).values_list("clan_a", flat=True))


def last_opponents(war: War) -> dict[int, int]:
    """Who met whom in the war before this one, both ways round."""
    last = (
        War.objects.filter(starts_at__lt=war.starts_at)
        .exclude(status=War.Status.CANCELLED)
        .order_by("-starts_at")
        .first()
    )
    opponents: dict[int, int] = {}
    if last is not None:
        for a, b in last.matches.filter(clan_b__isnull=False).values_list("clan_a", "clan_b"):
            opponents[a], opponents[b] = b, a
    return opponents


def create_matches(war: War, clan_ids: Collection[int], points: Mapping[int, int]) -> None:
    """Pair these clans. The caller has locked the war and checked that there are at least two."""
    ranked = rank_clans(clan_ids, points)
    bye = take_bye(ranked, clans_with_bye(war))
    matches = [
        WarMatch(war=war, clan_a_id=a, clan_b_id=b)
        for a, b in pair_neighbours(ranked, last_opponents(war))
    ]
    if bye is not None:
        matches.append(WarMatch(war=war, clan_a_id=bye))
    WarMatch.objects.bulk_create(matches)
