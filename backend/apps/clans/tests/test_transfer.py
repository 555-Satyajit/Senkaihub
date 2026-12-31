import pytest

from apps.clans.models import ClanEvent
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


def _transfer(actor, target):
    return Api(actor).post("alpha/transfer", {"username": getattr(target, "username", target)})


@pytest.mark.parametrize("role", ["co_leader", "officer", "member"])
def test_transfer(clan, role):
    old, new = leader_of(clan), add_user(clan, role)
    res = _transfer(old, new)
    assert res.status_code == 200
    data = res.json()
    assert (data["leader"]["username"], data["viewer"]["role"]) == (new.username, "co_leader")
    assert "disband" not in data["viewer"]["permissions"]
    assert leader_of(clan) == new
    event = ClanEvent.objects.get()
    assert (event.kind, event.actor, event.target) == ("leader_changed", old, new)
    assert event.details == {"old_leader_role": "co_leader"}
    # Now they are free to go.
    assert Api(old).post("alpha/leave").status_code == 204


def test_old_leader_becomes_a_member_when_co_leader_seats_are_full(clan):
    old, new = leader_of(clan), add_user(clan)
    for _ in range(3):
        add_user(clan, "co_leader")
    assert _transfer(old, new).json()["viewer"]["role"] == "member"


def test_a_promoted_co_leader_frees_their_own_seat(clan):
    old = leader_of(clan)
    co_leaders = [add_user(clan, "co_leader") for _ in range(3)]
    assert _transfer(old, co_leaders[0]).json()["viewer"]["role"] == "co_leader"
    assert clan.memberships.filter(role="co_leader").count() == 3


def test_refusals(clan):
    leader = leader_of(clan)
    assert error(_transfer(leader, leader)) == (400, "cannot_target_self")
    assert error(_transfer(leader, UserFactory())) == (404, "member_not_found")
    assert error(_transfer(leader, "ghost")) == (404, "member_not_found")
    member = add_user(clan)
    assert error(_transfer(add_user(clan, "co_leader"), member)) == (403, "insufficient_role")
    assert error(_transfer(UserFactory(), member)) == (403, "not_a_member")
    assert error(_transfer(None, member)) == (401, "not_authenticated")
    assert leader_of(clan) == leader
