"""Who won. Pure rules first, then the services that save what they say.

Everything is counted from the votes and the matches each time and never added up, so publishing
twice or recalculating later gives the same results.
"""

from collections.abc import Iterable

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Prefetch, Q, QuerySet

from apps.clans.models import Clan
from apps.posts.models import Post
from apps.wars import standings
from apps.wars.models import War, WarDuel, WarEntry, WarMatch

Result = WarMatch.Result


def duel_result(votes_a: int, votes_b: int, *, a_out: bool, b_out: bool) -> str:
    """The drawing with more votes wins. One without an opponent wins whatever the votes say."""
    if a_out != b_out:
        return Result.B if a_out else Result.A
    if a_out or votes_a == votes_b or votes_a + votes_b < settings.WAR_MIN_DUEL_VOTES:
        return Result.DRAW
    return Result.A if votes_a > votes_b else Result.B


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


def duels_with_votes() -> QuerySet[WarDuel]:
    """Duels with `count_a`, `count_b` and `count_voided`, and the posts that decide them."""
    counted = Q(votes__voided_at__isnull=True)
    return WarDuel.objects.select_related("entry_a__post", "entry_b__post").annotate(
        count_a=Count("votes", filter=counted & Q(votes__choice="a")),
        count_b=Count("votes", filter=counted & Q(votes__choice="b")),
        count_voided=Count("votes", filter=~counted),
    )


def is_out(entry: WarEntry | None, *, published: bool) -> bool:
    """Whether the drawing doesn't count.

    Once the war is published, deleting a post or holding it for a check changes nothing: then
    what was decided at publishing stays.
    """
    if entry is None:
        return True
    if entry.post is not None and entry.post.apex_status == Post.ApexStatus.EXCLUDED:
        return True
    if entry.post is not None and entry.post.apex_status == Post.ApexStatus.ELIGIBLE:
        return False
    return entry.is_out if published else True


def result_now(duel: WarDuel, *, published: bool) -> str:
    """What the duel's votes and posts say at this moment. The duel is from duels_with_votes."""
    return duel_result(
        duel.count_a,
        duel.count_b,
        a_out=is_out(duel.entry_a, published=published),
        b_out=is_out(duel.entry_b, published=published),
    )


def provisional_match_result(match: WarMatch) -> str:
    """The result if the war were published now, for admins. Needs `duels` prefetched from
    duels_with_votes, and both clans."""
    return match_result(
        [result_now(duel, published=False) for duel in match.duels.all()],
        is_bye=match.is_bye,
        a_gone=match.clan_a.status == Clan.Status.DISBANDED,
        b_gone=match.clan_b is not None and match.clan_b.status == Clan.Status.DISBANDED,
    )


def _settle_duel(duel: WarDuel, *, published: bool) -> None:
    duel.result = result_now(duel, published=published)
    duel.save(update_fields=["result"])
    for entry in (duel.entry_a, duel.entry_b):
        if entry is not None:
            entry.is_out = is_out(entry, published=published)
            entry.save(update_fields=["is_out"])


def settle_matches(war: War) -> None:
    """Save the result of every duel and match. The caller has locked the war."""
    published = war.status == War.Status.PUBLISHED
    matches = war.matches.select_related("clan_a", "clan_b")
    for match in matches.prefetch_related(Prefetch("duels", queryset=duels_with_votes())):
        duels = list(match.duels.all())
        for duel in duels:
            _settle_duel(duel, published=published)
        if not published:
            # Remembered, so that a clan that disbands later keeps the result it earned.
            match.a_gone = match.clan_a.status == Clan.Status.DISBANDED
            match.b_gone = match.clan_b is not None and match.clan_b.status == Clan.Status.DISBANDED
        match.result = match_result(
            [duel.result for duel in duels],
            is_bye=match.is_bye,
            a_gone=match.a_gone,
            b_gone=match.b_gone,
        )
        match.save(update_fields=["a_gone", "b_gone", "result"])


def recalculate(war_id: int) -> bool:
    """Count a published war again, after votes were voided or a post was excluded. Corrects the
    season's table, and its awards if it is over. False if the war isn't published."""
    with transaction.atomic():
        war = War.objects.select_for_update().get(pk=war_id)
        if war.status != War.Status.PUBLISHED:
            return False
        season = standings.lock_season(war.season_id)
        settle_matches(war)
        standings.rebuild(season)
    return True
