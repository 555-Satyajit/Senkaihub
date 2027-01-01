from datetime import timedelta

import pytest

from apps.clans.membership_services import disband_clan
from apps.clans.models import Clan
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import leader_of
from apps.wars import results, standings
from apps.wars.models import (
    ClanAward,
    ClanSeasonStanding,
    War,
    WarDuel,
    WarMatch,
    WarRegistration,
    WarSeason,
    WarTheme,
)
from apps.wars.tests.helpers import MONDAY, WEEK, WarApi, big_clan, set_flag

pytestmark = pytest.mark.django_db


def played(season, number, *matches):
    """A published war. Each match is (clan a, clan b or None, duels won by a, by b)."""
    starts = season.starts_at + (number - 1) * WEEK
    theme = WarTheme.objects.get_or_create(title="Rain")[0]
    war = War.objects.create(
        season=season,
        number=number,
        theme=theme,
        status="published",
        starts_at=starts,
        registration_closes_at=starts,
        submissions_close_at=starts,
        voting_closes_at=starts,
        results_at=starts + WEEK,
    )
    for clan_a, clan_b, won_a, won_b in matches:
        for clan in filter(None, (clan_a, clan_b)):
            WarRegistration.objects.create(war=war, clan=clan)
        result = "a" if won_a > won_b else "b" if won_b > won_a else "draw"
        match = WarMatch.objects.create(
            war=war, clan_a=clan_a, clan_b=clan_b, result=result if clan_b else "bye"
        )
        if clan_b:
            outcomes = ["a"] * won_a + ["b"] * won_b
            outcomes += ["draw"] * (3 - len(outcomes))
            WarDuel.objects.bulk_create(
                WarDuel(match=match, slot=slot, result=outcome)
                for slot, outcome in enumerate(outcomes, start=1)
            )
    standings.rebuild(season)
    return war


@pytest.fixture
def season(db, clock):
    return WarSeason.objects.create(number=1, starts_at=MONDAY, ends_at=MONDAY + 8 * WEEK)


@pytest.fixture
def clans(db, clock):
    return [big_clan(1, slug=slug, name=slug.title()) for slug in ("ant", "bee", "cat", "dog")]


def table(season):
    rows = ClanSeasonStanding.objects.filter(season=season).order_by("rank")
    return [
        (r.clan.slug, r.vp, r.wins, r.draws, r.losses, r.byes, r.duels_won)
        for r in rows.select_related("clan")
    ]


def test_points_and_order(season, clans):
    ant, bee, cat, dog = clans
    played(season, 1, (ant, bee, 2, 1), (cat, dog, 1, 1))
    played(season, 2, (bee, ant, 3, 0), (cat, None, 0, 0))
    assert table(season) == [
        ("bee", 3, 1, 0, 1, 0, 4),
        ("ant", 3, 1, 0, 1, 0, 2),
        ("cat", 2, 0, 1, 0, 1, 1),
        ("dog", 1, 0, 1, 0, 0, 1),
    ]


def test_ties_go_to_wins_then_to_the_earlier_registration(season, clans):
    ant, bee, cat, dog = clans
    # Cat: one win. Dog: three draws. Both have 3 points and 2 duels.
    played(season, 1, (cat, ant, 2, 0), (dog, bee, 1, 1))
    played(season, 2, (dog, bee, 1, 1))
    played(season, 3, (dog, bee, 0, 0))
    # Dog and Bee are equal in everything, so the first to register leads.
    for days, clan, expected in ((1, dog, "dog"), (2, bee, "bee")):
        first = WarRegistration.objects.filter(clan=clan, war__number=1)
        first.update(created_at=MONDAY - timedelta(days=days))
        standings.rebuild(season)
        rows = [row[0] for row in table(season)]
        assert (rows[0], rows[1], rows[3]) == ("cat", expected, "ant")


def test_rebuilding_changes_nothing_and_cancelled_wars_do_not_count(season, clans):
    ant, bee, cat, dog = clans
    war = played(season, 1, (ant, bee, 2, 1))
    played(season, 2, (cat, dog, 0, 3))
    before = table(season)
    for _ in range(3):
        standings.rebuild(season)
    assert table(season) == before
    War.objects.filter(pk=war.pk).update(status="cancelled")
    standings.rebuild(season)
    assert [row[0] for row in table(season)] == ["dog", "cat"]


def test_the_leaderboard_endpoint(season, clans, django_assert_num_queries, monkeypatch):
    ant, bee, cat, dog = clans
    empty = WarApi().get("leaderboard").json()
    assert (empty["season"]["number"], empty["seasons"], empty["items"]) == (1, [1], [])
    played(season, 1, (ant, bee, 3, 0), (cat, dog, 2, 1))
    disband_clan(cat)
    Clan.objects.filter(pk=bee.pk).update(status="suspended")
    with django_assert_num_queries(2):
        body = WarApi().get("leaderboard").json()
    assert [(row["rank"], row["clan"] and row["clan"]["slug"]) for row in body["items"]] == [
        (1, "ant"),
        (2, None),
        (3, "dog"),
        (4, None),
    ]
    assert body["items"][0] == {
        "rank": 1,
        "clan": {"slug": "ant", "name": "Ant", "tag": ant.tag, "crest_url": ""},
        "vp": 3,
        "wins": 1,
        "draws": 0,
        "losses": 0,
        "byes": 0,
        "duels_won": 3,
    }
    assert body["mine"] is None
    monkeypatch.setattr("apps.wars.result_selectors.LEADERBOARD_SIZE", 1)
    mine = WarApi(leader_of(dog)).get("leaderboard").json()
    assert (len(mine["items"]), mine["mine"]["rank"]) == (1, 3)
    assert error(WarApi().get("leaderboard", season=9)) == (404, "season_not_found")


def test_an_older_season_stays_readable(season, clans):
    ant, bee, *_ = clans
    played(season, 1, (ant, bee, 3, 0))
    WarSeason.objects.filter(pk=season.pk).update(status="finished")
    WarSeason.objects.create(number=2, starts_at=season.ends_at, ends_at=season.ends_at + 8 * WEEK)
    body = WarApi().get("leaderboard").json()
    assert (body["season"]["number"], body["seasons"], body["items"]) == (2, [2, 1], [])
    old = WarApi().get("leaderboard", season=1).json()
    assert (old["season"]["status"], len(old["items"])) == ("finished", 2)


def test_before_the_first_season(db, clock):
    assert WarApi().get("leaderboard").json() == {
        "season": None,
        "seasons": [],
        "items": [],
        "mine": None,
    }


def test_the_season_ends_with_awards_that_follow_corrections(season, clans, clock):
    ant, bee, cat, dog = clans
    war = played(season, 1, (ant, bee, 3, 0), (cat, dog, 2, 1))
    assert not ClanAward.objects.exists()
    clock.go(season.ends_at, runs=2)
    season.refresh_from_db()
    assert season.status == "finished"

    def awards():
        return list(ClanAward.objects.order_by("rank").values_list("rank", "clan__slug"))

    assert awards() == [(1, "ant"), (2, "cat"), (3, "dog")]
    assert Api().get("ant").json()["awards"] == [{"season": 1, "rank": 1}]
    assert Api().get("bee").json()["awards"] == []
    # These duels have no drawings, so counting again makes everything a draw.
    results.recalculate(war.pk)
    assert {row[1] for row in table(season)} == {1}
    assert len(awards()) == 3
    assert awards() == [(rank, row[0]) for rank, row in enumerate(table(season)[:3], start=1)]


def test_cards_show_the_place_in_the_running_season(season, clans, django_assert_num_queries):
    ant, bee, cat, _ = clans
    played(season, 1, (ant, bee, 3, 0), (cat, None, 0, 0))
    api = Api()
    api.get()
    with django_assert_num_queries(2):
        cards = {card["slug"]: card for card in api.get().json()["items"]}
    places = {slug: (card["season_vp"], card["season_rank"]) for slug, card in cards.items()}
    assert places == {"ant": (3, 1), "cat": (1, 2), "bee": (0, 3), "dog": (None, None)}
    assert api.get("ant").json()["season_rank"] == 1
    set_flag(False)
    assert api.get("ant").json()["season_rank"] is None
    set_flag(True)
    WarSeason.objects.update(status="finished")
    assert api.get("ant").json()["season_rank"] is None


def test_clan_history(season, clans, django_assert_num_queries):
    ant, bee, cat, _ = clans
    wars = [
        played(season, 1, (ant, bee, 2, 1)),
        played(season, 2, (cat, ant, 3, 0)),
        played(season, 3, (ant, None, 0, 0)),
    ]
    War.objects.filter(pk=played(season, 4, (ant, bee, 3, 0)).pk).update(status="review")
    standings.rebuild(season)
    Clan.objects.filter(pk=cat.pk).update(status="suspended")
    api = Api()
    api.get("ant/wars")
    with django_assert_num_queries(3):  # clan, matches, record
        body = api.get("ant/wars").json()
    assert body["record"] == {"wins": 1, "draws": 0, "losses": 1, "byes": 1}
    assert body["next_cursor"] is None
    assert body["season"] == {
        **body["record"],
        "number": 1,
        "is_finished": False,
        "vp": 4,
        "rank": 1,
    }
    assert [
        (i["war_id"], i["outcome"], i["duels_won"], i["duels_lost"], i["vp"]) for i in body["items"]
    ] == [
        (wars[2].pk, "bye", 0, 0, 1),
        (wars[1].pk, "loss", 0, 3, 0),
        (wars[0].pk, "win", 2, 1, 3),
    ]
    assert [i["opponent"] and i["opponent"]["slug"] for i in body["items"]] == [None, None, "bee"]
    assert error(api.get("cat/wars")) == (404, "clan_not_found")
    assert error(api.get("ant/wars", cursor="x")) == (400, "invalid_cursor")
    set_flag(False)
    assert error(api.get("ant/wars")) == (400, "FEATURE_DISABLED")


def test_history_pages(season, clans, monkeypatch):
    ant, bee, *_ = clans
    monkeypatch.setattr("apps.wars.result_selectors.HISTORY_PAGE_SIZE", 2)
    for number in range(1, 6):
        played(season, number, (ant, bee, 1, 0))
    numbers, cursor = [], None
    for _ in range(3):
        page = Api().get("ant/wars", **({"cursor": cursor} if cursor else {})).json()
        numbers += [item["number"] for item in page["items"]]
        cursor = page["next_cursor"]
    assert (numbers, cursor) == ([5, 4, 3, 2, 1], None)
