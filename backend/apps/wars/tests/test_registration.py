from datetime import timedelta

import pytest

from apps.clans.models import Clan
from apps.clans.tests.api_client import error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.users.tests.factories import UserFactory
from apps.wars.models import WarRegistration
from apps.wars.tests.helpers import MONDAY, TUESDAY, WEEK, WarApi, big_clan, enter_clans

pytestmark = pytest.mark.django_db


def viewer_of(user) -> dict:
    return WarApi(user).get().json()["viewer"]


def test_a_manager_registers_and_withdraws_the_clan(war):
    clan = big_clan()
    api = WarApi(add_user(clan, "co_leader"))
    assert api.get().json()["viewer"]["can_register"]
    assert api.register().status_code == 204
    registration = WarRegistration.objects.get()
    assert (registration.war, registration.clan) == (war, clan)
    viewer = api.get().json()["viewer"]
    assert (viewer["registered"], viewer["can_register"], viewer["can_withdraw"]) == (
        True,
        False,
        True,
    )
    assert error(api.register()) == (409, "already_registered")
    assert api.withdraw().status_code == 204
    assert api.withdraw().status_code == 204  # nothing left to withdraw
    assert not WarRegistration.objects.exists()


@pytest.mark.parametrize("role", ["member", "officer"])
def test_other_roles_cannot_register(war, role):
    user = add_user(big_clan(), role)
    for call in (WarApi(user).register, WarApi(user).withdraw):
        assert error(call()) == (403, "insufficient_role")
    assert not viewer_of(user)["can_register"]


def test_people_without_a_clan_cannot_register(war):
    api = WarApi(UserFactory())
    assert error(api.register()) == (403, "insufficient_role")
    assert api.get().json()["viewer"] is None
    assert error(WarApi().register()) == (401, "not_authenticated")


def test_a_small_clan_cannot_register(war):
    user = leader_of(big_clan(4))
    assert error(WarApi(user).register()) == (409, "not_enough_members")
    assert not viewer_of(user)["can_register"]


def test_a_suspended_clan_is_read_only(war):
    clan = big_clan()
    user = leader_of(clan)
    Clan.objects.update(status="suspended")
    assert error(WarApi(user).register()) == (403, "clan_suspended")
    assert not viewer_of(user)["can_manage"]


def test_the_time_decides_even_if_the_task_is_late(war, clock):
    user = leader_of(big_clan())
    clock.now = TUESDAY + timedelta(minutes=3)
    war.refresh_from_db()
    assert war.status == "registration"
    assert error(WarApi(user).register()) == (409, "registration_closed")
    assert error(WarApi(user).withdraw()) == (409, "registration_closed")
    assert not viewer_of(user)["can_register"]


def test_without_a_war_there_is_nothing_to_register_for(db):
    assert error(WarApi(leader_of(big_clan())).register()) == (404, "no_current_war")


def test_matches_are_public_and_name_no_hidden_clan(war, clock):
    alpha, beta, gamma = big_clan(slug="alpha"), big_clan(slug="beta"), big_clan(slug="gamma")
    enter_clans(war, alpha, beta, gamma)
    assert WarApi().get().json()["matches"] == []
    clock.go(TUESDAY)
    body = WarApi().get().json()
    assert (body["status"], body["season"], body["number"]) == ("submission", 1, 1)
    assert body == WarApi().get(str(war.pk)).json()
    shown = {clan["slug"] for m in body["matches"] for clan in (m["clan_a"], m["clan_b"]) if clan}
    assert shown == {"alpha", "beta", "gamma"}
    assert sorted(m["is_bye"] for m in body["matches"]) == [False, True]
    assert {m["result"] for m in body["matches"]} == {None}

    Clan.objects.filter(pk=alpha.pk).update(status="suspended")
    response = WarApi().get()
    assert alpha.name not in response.content.decode()
    viewer = viewer_of(leader_of(beta))
    assert viewer["match_id"] in {m["id"] for m in body["matches"]}


def test_a_finished_war_stays_current_for_a_week(war, clock):
    enter_clans(war, big_clan(), big_clan())
    clock.go(TUESDAY)
    war.theme.__class__.objects.update(is_active=False)  # so that no new war opens
    clock.go(MONDAY + WEEK)
    assert WarApi().get().json()["status"] == "published"
    clock.go(MONDAY + 2 * WEEK)
    assert error(WarApi().get()) == (404, "no_current_war")


@pytest.mark.parametrize("war_id", ["999", "0", str(2**70)])
def test_an_unknown_war_is_a_404(db, war_id):
    assert error(WarApi().get(war_id)) == (404, "war_not_found")


def test_reading_takes_the_same_queries_for_many_matches(war, clock, django_assert_num_queries):
    user = leader_of(big_clan())
    enter_clans(war, *(make_clan() for _ in range(10)))
    clock.go(TUESDAY)
    api = WarApi(user)
    api.get()
    # Session, user, war, matches, membership, registration.
    with django_assert_num_queries(6):
        api.get()
