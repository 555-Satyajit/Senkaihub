import pytest

from apps.clans.models import Clan, ClanApplication, ClanEvent, ClanMembership
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(slug="alpha", join_policy="open")


@pytest.mark.parametrize("role", ["co_leader", "officer", "member"])
def test_members_can_leave_and_join_again(clan, role):
    user = add_user(clan, role)
    assert Api(user).post("alpha/leave").status_code == 204
    clan.refresh_from_db()
    assert clan.member_count == clan.memberships.count() == 1
    event = ClanEvent.objects.get()
    assert (event.kind, event.actor) == ("left", user)
    assert Api(user).post("alpha/join").status_code == 200
    assert ClanMembership.objects.get(user=user).role == "member"


def test_leader_with_members_has_to_transfer_first(clan):
    add_user(clan)
    assert error(Api(leader_of(clan)).post("alpha/leave")) == (409, "leader_must_transfer")
    assert clan.memberships.count() == 2


def test_leader_who_is_alone_disbands_the_clan(clan):
    leader = leader_of(clan)
    application = ClanApplication.objects.create(clan=clan, user=UserFactory())
    assert Api(leader).post("alpha/leave").status_code == 204
    clan.refresh_from_db()
    assert (clan.status, clan.member_count) == ("disbanded", 0)
    assert clan.disbanded_at is not None
    assert clan.names_released_at is None
    assert not clan.memberships.exists()
    application.refresh_from_db()
    assert application.status == "cancelled"
    assert ClanEvent.objects.get().kind == "disbanded"
    assert error(Api(leader).get("alpha")) == (404, "clan_not_found")


def test_who_cannot_leave(clan):
    assert error(Api().post("alpha/leave")) == (401, "not_authenticated")
    assert error(Api(UserFactory()).post("alpha/leave")) == (403, "not_a_member")
    assert error(Api(UserFactory()).post("nope/leave")) == (404, "clan_not_found")
    member = add_user(clan)
    Clan.objects.filter(pk=clan.pk).update(status="suspended")
    assert error(Api(member).post("alpha/leave")) == (403, "clan_suspended")


def test_last_member_of_a_clan_without_a_leader_disbands_it(clan):
    member = add_user(clan)
    leader_of(clan).delete()
    assert Api(member).post("alpha/leave").status_code == 204
    clan.refresh_from_db()
    assert (clan.status, clan.member_count) == ("disbanded", 0)
