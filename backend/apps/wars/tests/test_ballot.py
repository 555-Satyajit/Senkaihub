from collections import Counter
from uuid import uuid4

import pytest

from apps.clans.tests.api_client import error
from apps.clans.tests.factories import add_user
from apps.posts.models import Post
from apps.wars import ballot
from apps.wars.models import WarDuel, WarEntry, WarTheme
from apps.wars.tests.helpers import (
    SUNDAY,
    TUESDAY,
    WarApi,
    add_entry,
    add_votes,
    big_clan,
    enter_clans,
    voter,
)

pytestmark = pytest.mark.django_db


def leaves(value, path="") -> dict[str, object]:
    """Every key and value of a JSON body, by path."""
    if isinstance(value, dict):
        return {
            k: v for key, item in value.items() for k, v in leaves(item, f"{path}.{key}").items()
        }
    return {path: value}


def test_the_response_holds_two_images_and_nothing_else(voting_war):
    response = WarApi(voter()).ballot()
    assert response["Cache-Control"] == "no-store"
    found = leaves(response.json())
    assert found.keys() == {
        ".duel.id",
        ".duel.theme",
        ".duel.left.image_url",
        ".duel.right.image_url",
        ".remaining",
    }
    duel = WarDuel.objects.get(public_id=found[".duel.id"])
    assert found[".duel.theme"] == WarTheme.objects.get(pk=voting_war.theme_id).title
    assert found[".remaining"] == 3
    images = {found[".duel.left.image_url"], found[".duel.right.image_url"]}
    assert images == {duel.entry_a.blind_image_url, duel.entry_b.blind_image_url}
    for url in images:
        name = url.removeprefix("https://media.test/wars/").removesuffix(".webp")
        assert len(name) == 36  # a random UUID, and nothing else in the address


def test_a_reload_keeps_the_sides_and_half_of_all_voters_see_them_swapped(voting_war):
    duel = WarDuel.objects.first()
    for user_id in range(5):
        assert ballot.left_choice(user_id, duel.pk) == ballot.left_choice(user_id, duel.pk)
    for duel_id in (duel.pk, duel.pk + 1):
        sides = Counter(ballot.left_choice(user_id, duel_id) for user_id in range(2000))
        assert 900 < sides["a"] < 1100
    # One voter doesn't always get clan A on the same side either.
    assert {ballot.left_choice(1, duel_id) for duel_id in range(20)} == {"a", "b"}


def test_duels_with_the_fewest_votes_come_first_in_random_order(voting_war):
    first, second, third = WarDuel.objects.order_by("slot")
    add_votes(first, a=2)
    seen = {WarApi(voter()).ballot().json()["duel"]["id"] for _ in range(25)}
    assert seen == {str(second.public_id), str(third.public_id)}


def test_skipped_duels_are_left_out_but_still_counted(voting_war):
    api, skipped = WarApi(voter()), []
    for _ in range(3):
        body = api.ballot(*skipped).json()
        assert body["remaining"] == 3
        assert body["duel"]["id"] not in skipped
        skipped.append(body["duel"]["id"])
    assert api.ballot(*skipped).json() == {"duel": None, "remaining": 3}
    assert error(api.ballot("nonsense")) == (400, "invalid_skip")
    assert error(api.ballot(*(str(uuid4()) for _ in range(51)))) == (400, "invalid_skip")


def test_duels_that_a_vote_cannot_decide_are_left_out(open_war, alpha, beta, clock, fake_r2):
    for _ in range(3):
        add_entry(open_war, alpha, r2=fake_r2)
    for _ in range(2):
        add_entry(open_war, beta, r2=fake_r2)  # no third drawing
    clock.go(SUNDAY.replace(day=8))
    api = WarApi(voter())
    assert api.ballot().json()["remaining"] == 2
    entry = WarEntry.objects.filter(clan=beta, slot=1).get()
    Post.objects.filter(pk=entry.post_id).update(apex_status="excluded")
    assert api.ballot().json()["remaining"] == 1
    WarEntry.objects.filter(clan=alpha, slot=2).get().post.delete()
    assert api.ballot().json() == {"duel": None, "remaining": 0}


def test_own_duels_and_closed_times(voting_war, alpha, clock):
    assert WarApi(add_user(alpha, trust_level=1)).ballot().json() == {"duel": None, "remaining": 0}
    assert error(WarApi().ballot()) == (401, "not_authenticated")
    newcomer = voter(trust_level=0)
    response = WarApi(newcomer).ballot()
    assert error(response) == (403, "cannot_vote")
    assert "trust" not in response.json()["message"].lower()
    clock.now = SUNDAY
    assert error(WarApi(voter()).ballot()) == (409, "voting_closed")


def test_the_number_of_queries_does_not_grow(
    war, clock, alpha, beta, fake_r2, django_assert_num_queries
):
    clans = [alpha, beta, *(big_clan() for _ in range(4))]
    enter_clans(war, *clans)
    clock.go(TUESDAY)
    for clan in clans * 3:
        add_entry(war, clan, r2=fake_r2)
    clock.go(SUNDAY.replace(day=8))
    api = WarApi(voter(last_active_at=clock.now))
    assert api.ballot().json()["remaining"] == 9
    # Session, user, war, membership, clan history and the duels.
    with django_assert_num_queries(6):
        api.ballot()
