"""Which drawings fight. Chosen by the clan, and filled up when submissions close."""

from collections.abc import Iterable

from apps.posts.apex_status import is_apex_banned
from apps.posts.models import Post
from apps.wars.models import War, WarDuel, WarEntry

SLOTS = (1, 2, 3)


def can_fight(entry: WarEntry) -> bool:
    """Whether the drawing may take a place. Needs select_related("post", "artist")."""
    return (
        entry.post is not None
        and entry.post.apex_status == Post.ApexStatus.ELIGIBLE
        and entry.artist is not None
        and entry.artist.is_active
        and not is_apex_banned(entry.artist)
    )


def choose(entries: Iterable[WarEntry]) -> dict[int, WarEntry]:
    """The final lineup by slot: the clan's choice, with gaps filled by its earliest entries."""
    able = [entry for entry in entries if can_fight(entry)]
    lineup = {entry.slot: entry for entry in able if entry.slot is not None}
    spare = iter([entry for entry in able if entry.slot is None])
    for slot in SLOTS:
        if slot not in lineup and (entry := next(spare, None)):
            lineup[slot] = entry
    return lineup


def save(entries: Iterable[WarEntry], lineup: dict[int, WarEntry]) -> None:
    """Store a clan's lineup. Every slot is cleared first: two entries can't share one, not even
    while they swap."""
    WarEntry.objects.filter(pk__in=[entry.pk for entry in entries]).update(slot=None)
    for slot, entry in lineup.items():
        WarEntry.objects.filter(pk=entry.pk).update(slot=slot)


def close(war: War) -> None:
    """Make the lineups final and create the duels. The caller locked the war and its clans."""
    # Posts before entries, like somebody who deletes a post.
    list(
        Post.objects.select_for_update(of=("self",))
        .filter(war_entry__war=war)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    by_clan: dict[int, list[WarEntry]] = {}
    entries = WarEntry.objects.filter(war=war).select_related("post", "artist")
    for entry in entries.order_by("created_at", "pk"):
        by_clan.setdefault(entry.clan_id, []).append(entry)
    lineups = {clan_id: choose(found) for clan_id, found in by_clan.items()}
    for clan_id, lineup in lineups.items():
        save(by_clan[clan_id], lineup)
    WarDuel.objects.bulk_create(
        WarDuel(
            match=match,
            slot=slot,
            entry_a=lineups.get(match.clan_a_id, {}).get(slot),
            entry_b=lineups.get(match.clan_b_id, {}).get(slot),
        )
        for match in war.matches.filter(clan_b__isnull=False)
        for slot in SLOTS
    )
