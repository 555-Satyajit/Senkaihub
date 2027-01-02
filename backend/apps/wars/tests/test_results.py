from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.clans.membership_services import disband_clan
from apps.clans.tests.api_client import error
from apps.clans.tests.factories import leader_of
from apps.notifications.models import Notification
from apps.posts.models import Post
from apps.users.models import Block
from apps.users.tests.factories import UserFactory
from apps.wars import results, schedule
from apps.wars.models import ClanSeasonStanding, WarDuel, WarEntry, WarMatch, WarVote
from apps.wars.results import duel_result, match_result
from apps.wars.tests.helpers import (
    FRIDAY,
    SUNDAY,
    TUESDAY,
    WEEK,
    WarApi,
    add_entry,
    add_votes,
    big_clan,
    enter_clans,
    voter,
)
from apps.wars.vote_services import void_votes

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("votes", "out", "expected"),
    [
        ((7, 3), (False, False), "a"),
        ((3, 7), (False, False), "b"),
        ((5, 5), (False, False), "draw"),
        ((9, 0), (False, False), "draw"),  # one vote short of the minimum
        ((10, 0), (False, False), "a"),
        ((0, 0), (False, True), "a"),
        ((9, 1), (True, False), "b"),  # whatever the votes said
        ((9, 1), (True, True), "draw"),
    ],
)
def test_who_wins_a_duel(votes, out, expected):
    assert duel_result(*votes, a_out=out[0], b_out=out[1]) == expected


@pytest.mark.parametrize(
    ("duels", "gone", "expected"),
    [
        (["a", "a", "b"], (False, False), "a"),
        (["draw", "b", "draw"], (False, False), "b"),
        (["a", "b", "draw"], (False, False), "draw"),
        (["draw"] * 3, (False, False), "draw"),
        (["a"] * 3, (True, False), "b"),
        (["b"] * 3, (False, True), "a"),
        (["b"] * 3, (True, True), "draw"),
    ],
)
def test_who_wins_a_match(duels, gone, expected):
    assert match_result(duels, is_bye=False, a_gone=gone[0], b_gone=gone[1]) == expected
    assert match_result([], is_bye=True, a_gone=False, b_gone=False) == "bye"


def _duels():
    return list(WarDuel.objects.order_by("slot"))


def _results():
    return [duel.result for duel in _duels()]


def _exclude(entry, status="excluded"):
    Post.objects.filter(pk=entry.post_id).update(apex_status=status)


def test_votes_decide_and_voided_ones_do_not_count(voting_war, publish):
    first, second, third = _duels()
    add_votes(first, a=8, b=4)
    add_votes(second, a=6, b=6)
    add_votes(third, a=7, b=9)
    dishonest = list(second.votes.filter(choice="a").values_list("pk", flat=True)[:2])
    void_votes(dishonest, by=None, reason="Same person")
    publish()
    assert _results() == ["a", "b", "b"]  # 8:4, 4:6, 7:9
    assert WarMatch.objects.get().result == "b"


def test_excluded_held_and_deleted_drawings_lose(voting_war, publish):
    first, second, third = _duels()
    for duel in (first, second, third):
        add_votes(duel, a=12)
    _exclude(first.entry_a)
    _exclude(second.entry_a, "held")
    third.entry_a.post.delete()
    publish()
    assert _results() == ["b", "b", "b"]
    assert WarEntry.objects.filter(is_out=True).count() == 3


def test_deleting_a_post_or_an_account_afterwards_changes_nothing(voting_war, publish):
    for duel in _duels():
        add_votes(duel, a=12)
    war = publish()
    first, second, third = _duels()
    first.entry_a.post.delete()
    second.entry_a.artist.delete()
    _exclude(third.entry_a, "held")
    voter_ids = WarVote.objects.values_list("voter", flat=True)
    get_user_model().objects.filter(pk__in=list(voter_ids)[:8]).delete()
    assert results.recalculate(war.pk)
    assert _results() == ["a"] * 3
    # A drawing that had already lost for that doesn't come back either.
    WarEntry.objects.filter(pk=first.entry_a_id).update(is_out=True)
    results.recalculate(war.pk)
    assert _results() == ["b", "a", "a"]


def test_recalculating_after_voiding_or_excluding(voting_war, publish):
    for duel in _duels():
        add_votes(duel, a=7, b=5)
    war = publish()
    assert _results() == ["a"] * 3
    first, second, third = _duels()
    bots = first.votes.filter(choice="a").values_list("pk", flat=True)
    void_votes(list(bots), by=None, reason="Bots")
    _exclude(second.entry_a)
    _exclude(third.entry_a)
    results.recalculate(war.pk)
    assert _results() == ["draw", "b", "b"]
    match = WarMatch.objects.get()
    assert match.result == "b"
    assert set(ClanSeasonStanding.objects.values_list("clan", "vp")) == {
        (match.clan_b_id, 3),
        (match.clan_a_id, 0),
    }


def test_a_clan_that_disbands_first_loses_and_later_keeps_its_win(voting_war, clock, publish):
    for duel in _duels():
        add_votes(duel, a=12)
    match = WarMatch.objects.get()
    disband_clan(match.clan_a)
    war = publish()
    assert WarMatch.objects.get().result == "b"
    disband_clan(match.clan_b)
    results.recalculate(war.pk)
    assert WarMatch.objects.get().result == "b"


def test_only_published_wars_are_recalculated(voting_war):
    assert not results.recalculate(voting_war.pk)
    assert _results() == ["pending"] * 3


def _not_found(war_id):
    return WarApi().get(f"{war_id}/results")


def test_nothing_is_there_before_publishing(voting_war, clock, publish):
    add_votes(_duels()[0], a=12)
    unknown = _not_found(999999)
    assert error(unknown) == (404, "results_not_found")
    for moment in (FRIDAY, SUNDAY):
        clock.go(moment)
        response = _not_found(voting_war.pk)
        assert (response.status_code, response.content) == (404, unknown.content)
    assert _not_found(2**80).status_code in (404, 422)
    publish()
    assert _not_found(voting_war.pk).status_code == 200


def test_a_cancelled_war_has_no_results(voting_war):
    schedule.cancel_war(voting_war.pk)
    assert error(_not_found(voting_war.pk)) == (404, "results_not_found")


def test_the_results_name_everyone_except_private_artists(
    voting_war, publish, django_assert_num_queries
):
    first, second, third = _duels()
    add_votes(first, a=7, b=4)
    add_votes(first, b=9, voided_at=FRIDAY)
    war = publish()
    hidden, removed = second.entry_a, third.entry_b
    get_user_model().objects.filter(pk=hidden.artist_id).update(is_private=True)
    removed.post.delete()
    api = WarApi()
    api.get(f"{war.pk}/results")  # warms the feature flag cache
    with django_assert_num_queries(4):  # war, matches, duels, which posts are public
        response = api.get(f"{war.pk}/results")
    body = response.json()
    assert (body["season"], body["number"], body["theme"]["title"]) == (1, 1, war.theme.title)
    [match] = body["matches"]
    assert (match["result"], match["is_bye"]) == ("a", False)
    assert {match["clan_a"]["slug"], match["clan_b"]["slug"]} == {"alpha", "beta"}
    one, two, three = match["duels"]
    post = first.entry_a.post
    assert one == {
        "slot": 1,
        "entry_a": {
            "votes": 7,
            "private_creator": False,
            "artist": {
                "username": first.entry_a.artist.username,
                "display_name": first.entry_a.artist.display_name,
                "avatar_url": first.entry_a.artist.avatar_url,
            },
            "post": {
                "public_id": str(post.public_id),
                "title": post.title,
                "image_url": post.image_url,
                "thumbnail_url": "",
                "blur_data_url": "",
                "is_spoiler": False,
            },
        },
        "entry_b": one["entry_b"],
        "result": "a",
        "is_walkover": False,
    }
    assert one["entry_b"]["votes"] == 4
    assert two["entry_a"] == {"votes": 0, "private_creator": True, "artist": None, "post": None}
    text = response.content.decode()
    assert hidden.artist.username not in text
    assert str(hidden.post.public_id) not in text
    assert three["entry_b"]["post"] is None
    assert three["entry_b"]["artist"]["username"] == removed.artist.username


def test_a_blocked_artist_is_hidden_from_the_one_who_blocked_them(voting_war, publish):
    entry = _duels()[0].entry_a
    war, viewer = publish(), UserFactory()
    Block.objects.create(blocker=viewer, blocked=entry.artist)
    names = [
        entry.artist.username in WarApi(user).get(f"{war.pk}/results").content.decode()
        for user in (None, viewer, entry.artist, UserFactory())
    ]
    assert names == [True, False, True, True]


def test_a_block_does_not_hide_an_entry_from_the_lineup(open_war, alpha, fake_r2):
    """Blocks change nothing about wars."""
    entry = add_entry(open_war, alpha, r2=fake_r2)
    Block.objects.create(blocker=entry.artist, blocked=leader_of(alpha))
    assert [item["id"] for item in WarApi(leader_of(alpha)).entries()] == [entry.pk]


def test_the_lineup_becomes_public_and_the_rest_the_clans(voting_war, publish):
    spare = WarEntry.objects.filter(clan__slug="alpha").first()
    WarDuel.objects.filter(entry_a=spare).update(entry_a=None)
    WarDuel.objects.filter(entry_b=spare).update(entry_b=None)
    WarEntry.objects.filter(pk=spare.pk).update(slot=None)
    publish()
    audiences = dict(Post.objects.values_list("war_entry", "audience"))
    assert audiences.pop(spare.pk) == "clan"
    assert set(audiences.values()) == {"public"}


def test_members_are_told_once(
    war, clock, alpha, beta, fake_r2, django_capture_on_commit_callbacks
):
    loner = big_clan()
    enter_clans(war, alpha, beta, loner)
    with django_capture_on_commit_callbacks(execute=True):
        clock.go(TUESDAY)
        clock.go(SUNDAY)
        assert not Notification.objects.filter(kind="war_result").exists()
        clock.go(SUNDAY + WEEK)
        results.recalculate(war.pk)
        clock.go(SUNDAY + WEEK)
    told = Notification.objects.filter(kind="war_result")
    assert told.count() == sum(c.memberships.count() for c in (alpha, beta, loner))
    bye = WarMatch.objects.get(war=war, clan_b=None)
    outcomes = dict(told.values_list("clan", "data__outcome"))
    assert outcomes.pop(bye.clan_a_id) == "bye"
    assert set(outcomes.values()) == {"draw"}
    client = Client()
    client.force_login(leader_of(bye.clan_a))
    [item] = [
        item
        for item in client.get("/api/notifications/").json()["items"]
        if item["kind"] == "war_result"
    ]
    assert item["war_outcome"] == "bye"


def test_admins_see_provisional_results_and_recalculate(voting_war, clock, publish):
    client = Client()
    client.force_login(get_user_model().objects.create_superuser("root", "root@x.test", "pw"))
    for duel in _duels():
        add_votes(duel, b=12)
    clock.go(SUNDAY)
    for model in ("warmatch", "warduel"):
        shown = client.get(f"/admin/wars/{model}/").content.decode()
        assert ("Clan B won" if model == "warmatch" else "Entry B won") in shown
    assert _results() == ["pending"] * 3
    war = publish()
    WarVote.objects.update(voided_at=SUNDAY)
    client.post("/admin/wars/war/", {"action": "recalculate", "_selected_action": [war.pk]})
    assert _results() == ["draw"] * 3
    for model in ("clanseasonstanding", "clanaward"):
        assert client.get(f"/admin/wars/{model}/").status_code == 200


def test_votes_are_refused_once_published(voting_war, publish):
    duel = _duels()[0]
    publish()
    for duel_id in (duel.public_id, uuid4()):
        response = WarApi(voter()).vote(duel_id)
        assert response.status_code in (404, 409)
