"""What people may read once a war is published: its results, the season's table and a clan's
history. None of these has anything about a war that isn't published."""

from django.db.models import Prefetch, Q

from apps.clans import access
from apps.clans.selectors import membership_of
from apps.posts.models import Post
from apps.posts.selectors import _visibility_q
from apps.users.visibility import users_not_hidden_from
from apps.wars import standings
from apps.wars.models import ClanSeasonStanding, War, WarEntry, WarMatch, WarSeason
from apps.wars.results import duels_with_votes
from apps.wars.selectors import MAX_ID, shown_clan
from common.cursors import decode_time_cursor, encode_cursor
from common.errors import RuleViolation

LEADERBOARD_SIZE = 100
HISTORY_PAGE_SIZE = 20


def _post_out(post: Post) -> dict:
    return {
        "public_id": post.public_id,
        "title": post.title,
        "image_url": post.image_url,
        "thumbnail_url": post.thumbnail_url,
        "blur_data_url": post.blur_data_url,
        "is_spoiler": post.is_spoiler,
    }


def _entry_out(
    entry: WarEntry | None, votes: int, public_posts: set[int], hidden: set[int]
) -> dict | None:
    """A drawing and its artist, as both may be shown now. A private artist's are hidden, like in
    the Hall of Fame, and so are those of somebody hidden from the viewer."""
    if entry is None:
        return None
    artist = entry.artist
    is_private = artist is not None and (
        artist.is_private or artist.deletion_requested_at is not None or artist.pk in hidden
    )
    shows_post = not is_private and entry.post_id in public_posts
    return {
        "votes": votes,
        "private_creator": is_private,
        "artist": {
            "username": artist.username,
            "display_name": artist.display_name,
            "avatar_url": artist.avatar_url,
        }
        if artist is not None and not is_private
        else None,
        "post": _post_out(entry.post) if shows_post else None,
    }


def _duel_out(duel, public_posts: set[int], hidden: set[int]) -> dict:
    out = [entry is None or entry.is_out for entry in (duel.entry_a, duel.entry_b)]
    return {
        "slot": duel.slot,
        "entry_a": _entry_out(duel.entry_a, duel.count_a, public_posts, hidden),
        "entry_b": _entry_out(duel.entry_b, duel.count_b, public_posts, hidden),
        "result": duel.result,
        "is_walkover": any(out),
    }


def get_results(war_id: int, viewer=None) -> dict:
    """Every duel of a published war. The same answer for one that isn't published as for one
    that doesn't exist."""
    war = None
    if 0 < war_id <= MAX_ID:
        wars = War.objects.select_related("season", "theme")
        war = wars.filter(pk=war_id, status=War.Status.PUBLISHED).first()
    if war is None:
        raise RuleViolation("results_not_found", "There are no results here yet.", status=404)
    duels = duels_with_votes().select_related(
        "entry_a__artist", "entry_b__artist", "entry_a__post", "entry_b__post"
    )
    matches = list(
        war.matches.select_related("clan_a", "clan_b").prefetch_related(
            Prefetch("duels", queryset=duels)
        )
    )
    public_posts = set(
        Post.objects.filter(_visibility_q(None), war_entry__war=war).values_list("pk", flat=True)
    )
    hidden = set()
    if viewer is not None and viewer.is_authenticated:
        artists = {
            entry.artist_id
            for match in matches
            for duel in match.duels.all()
            for entry in (duel.entry_a, duel.entry_b)
            if entry is not None and entry.artist_id is not None
        }
        hidden = artists - users_not_hidden_from(artists, viewer.pk)
    return {
        "war_id": war.pk,
        "season": war.season.number,
        "number": war.number,
        "theme": war.theme,
        "results_at": war.results_at,
        "matches": [
            {
                "id": match.pk,
                "clan_a": shown_clan(match.clan_a),
                "clan_b": shown_clan(match.clan_b),
                "is_bye": match.is_bye,
                "result": match.result,
                "duels": [_duel_out(duel, public_posts, hidden) for duel in match.duels.all()],
            }
            for match in matches
        ],
    }


def _season_out(season: WarSeason) -> dict:
    return {
        "number": season.number,
        "status": season.status,
        "starts_at": season.starts_at,
        "ends_at": season.ends_at,
    }


def _standing_out(row: ClanSeasonStanding) -> dict:
    return {
        "rank": row.rank,
        "clan": shown_clan(row.clan),
        "vp": row.vp,
        "wins": row.wins,
        "draws": row.draws,
        "losses": row.losses,
        "byes": row.byes,
        "duels_won": row.duels_won,
    }


def get_leaderboard(number: int | None, viewer) -> dict:
    """One season's table. Without a number the running season's, or else the last one's.

    A clan that is hidden or gone keeps its row, without its name, so that ranks have no gaps.
    """
    seasons = list(WarSeason.objects.order_by("-number"))
    if number is None:
        season = next(iter(seasons), None)
    else:
        season = next((season for season in seasons if season.number == number), None)
        if season is None:
            raise RuleViolation("season_not_found", "Season not found.", status=404)
    rows = ClanSeasonStanding.objects.filter(season=season).select_related("clan")
    membership = membership_of(viewer)
    mine = rows.filter(clan=membership.clan_id).first() if membership else None
    return {
        "season": _season_out(season) if season else None,
        "seasons": [season.number for season in seasons],
        "items": [_standing_out(row) for row in rows.order_by("rank")[:LEADERBOARD_SIZE]],
        "mine": _standing_out(mine) if mine else None,
    }


def _history_item(match: WarMatch, clan_id: int) -> dict:
    is_a = match.clan_a_id == clan_id
    outcome = standings.outcome_for(match, clan_id)
    return {
        "war_id": match.war_id,
        "season": match.war.season.number,
        "number": match.war.number,
        "theme": match.war.theme.title,
        "results_at": match.war.results_at,
        "opponent": shown_clan(match.clan_b if is_a else match.clan_a),
        "outcome": outcome,
        "duels_won": match.won_a if is_a else match.won_b,
        "duels_lost": match.won_b if is_a else match.won_a,
        "vp": standings.points_for(outcome),
    }


def _record(seasons: list[ClanSeasonStanding]) -> dict:
    return {
        "wins": sum(row.wins for row in seasons),
        "draws": sum(row.draws for row in seasons),
        "losses": sum(row.losses for row in seasons),
        "byes": sum(row.byes for row in seasons),
    }


def _season_record(row: ClanSeasonStanding) -> dict:
    return {
        **_record([row]),
        "number": row.season.number,
        "is_finished": row.season.status == WarSeason.Status.FINISHED,
        "vp": row.vp,
        "rank": row.rank,
    }


def get_clan_history(slug: str, viewer, cursor: str | None) -> dict:
    """The clan's published wars, newest first, with its record over all seasons."""
    clan, _ = access.visible_clan(slug, viewer)
    matches = WarMatch.objects.filter(
        Q(clan_a=clan) | Q(clan_b=clan), war__status=War.Status.PUBLISHED
    )
    if cursor:
        before, last_id = decode_time_cursor(cursor, "clan_wars")
        matches = matches.filter(
            Q(war__starts_at__lt=before) | Q(war__starts_at=before, pk__lt=last_id)
        )
    rows = list(
        standings.with_duels_won(matches)
        .select_related("war__season", "war__theme", "clan_a", "clan_b")
        .order_by("-war__starts_at", "-pk")[: HISTORY_PAGE_SIZE + 1]
    )
    page = rows[:HISTORY_PAGE_SIZE]
    seasons = list(
        ClanSeasonStanding.objects.filter(clan=clan)
        .select_related("season")
        .order_by("-season__number")
    )
    return {
        "record": _record(seasons),
        "season": _season_record(seasons[0]) if seasons else None,
        "items": [_history_item(match, clan.pk) for match in page],
        "next_cursor": encode_cursor("clan_wars", page[-1].war.starts_at, page[-1].pk)
        if len(rows) > HISTORY_PAGE_SIZE
        else None,
    }
