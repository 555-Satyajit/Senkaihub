import pytest

from apps.clans.models import Clan, ClanEvent
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

ROLES = ["leader", "co_leader", "officer", "member"]
NO = (403, "insufficient_role")
# Who may kick whom: actor -> targets.
CAN_KICK = {
    "leader": {"co_leader", "officer", "member"},
    "co_leader": {"officer", "member"},
    "officer": {"member"},
    "member": set(),
}
# Who may give whom which role: (actor, target) -> new roles.
CAN_ASSIGN = {
    ("leader", "co_leader"): {"co_leader", "officer", "member"},
    ("leader", "officer"): {"co_leader", "officer", "member"},
    ("leader", "member"): {"co_leader", "officer", "member"},
    ("co_leader", "officer"): {"officer", "member"},
    ("co_leader", "member"): {"officer", "member"},
}


@pytest.fixture
def clan():
    return make_clan(slug="alpha", role_titles={"officer": "Captain"})


def _pair(clan, actor_role, target_role):
    """Two different people with these roles; None when the clan can't have both."""
    if actor_role == target_role == "leader":
        return None
    people = [
        leader_of(clan) if role == "leader" else add_user(clan, role)
        for role in (actor_role, target_role)
    ]
    return people


@pytest.mark.parametrize("actor_role", ROLES)
@pytest.mark.parametrize("target_role", ROLES)
def test_kick_table(clan, actor_role, target_role):
    if (pair := _pair(clan, actor_role, target_role)) is None:
        leader = leader_of(clan)
        res = Api(leader).delete(f"alpha/members/{leader.username}")
        assert error(res) == (400, "cannot_target_self")
        return
    actor, target = pair
    before = clan.memberships.count()
    res = Api(actor).delete(f"alpha/members/{target.username}")
    clan.refresh_from_db()
    if target_role in CAN_KICK[actor_role]:
        assert res.status_code == 204
        assert clan.member_count == clan.memberships.count() == before - 1
        event = ClanEvent.objects.get()
        assert (event.kind, event.actor, event.target) == ("kicked", actor, target)
    else:
        assert error(res) == NO
        assert clan.member_count == clan.memberships.count() == before


@pytest.mark.parametrize("actor_role", ROLES)
@pytest.mark.parametrize("target_role", ROLES)
@pytest.mark.parametrize("new_role", ["co_leader", "officer", "member"])
def test_role_change_table(clan, actor_role, target_role, new_role):
    if (pair := _pair(clan, actor_role, target_role)) is None:
        leader = leader_of(clan)
        res = Api(leader).patch(f"alpha/members/{leader.username}", {"role": new_role})
        assert error(res) == (400, "cannot_target_self")
        return
    actor, target = pair
    res = Api(actor).patch(f"alpha/members/{target.username}", {"role": new_role})
    role = clan.memberships.get(user=target).role
    if new_role in CAN_ASSIGN.get((actor_role, target_role), set()):
        assert res.status_code == 200
        assert (res.json()["role"], role) == (new_role, new_role)
        events = [(event.kind, event.details) for event in ClanEvent.objects.all()]
        changed = {"from": target_role, "to": new_role}
        assert events == ([] if new_role == target_role else [("role_changed", changed)])
    else:
        assert error(res) == NO
        assert role == target_role


@pytest.mark.parametrize("role", ["leader", "king", ""])
def test_invalid_role(clan, role):
    target = add_user(clan)
    res = Api(leader_of(clan)).patch(f"alpha/members/{target.username}", {"role": role})
    assert error(res) == (400, "invalid_role")


def test_usernames_ignore_case_and_titles_are_returned(clan):
    add_user(clan, username="Naruto")
    res = Api(leader_of(clan)).patch("alpha/members/nARUTO", {"role": "officer"})
    assert (res.json()["username"], res.json()["title"]) == ("Naruto", "Captain")


@pytest.mark.parametrize(("role", "limit"), [("co_leader", 3), ("officer", 8)])
def test_role_limits(clan, role, limit):
    api, target = Api(leader_of(clan)), add_user(clan)
    holders = [add_user(clan, role) for _ in range(limit)]
    path = f"alpha/members/{target.username}"
    assert error(api.patch(path, {"role": role})) == (409, "role_full")
    assert api.patch(f"alpha/members/{holders[0].username}", {"role": role}).status_code == 200
    api.patch(f"alpha/members/{holders[0].username}", {"role": "member"})
    assert api.patch(path, {"role": role}).status_code == 200


def test_who_is_not_a_target_or_an_actor(clan):
    leader, elsewhere = Api(leader_of(clan)), add_user(make_clan())
    path = f"alpha/members/{elsewhere.username}"
    for res in (leader.patch(path, {"role": "officer"}), leader.delete(path)):
        assert error(res) == (404, "member_not_found")
    path = f"alpha/members/{add_user(clan).username}"
    for actor, expected in (
        (None, (401, "not_authenticated")),
        (UserFactory(), (403, "not_a_member")),
        (leader_of(elsewhere.clan_memberships.get().clan), (403, "not_a_member")),
    ):
        assert error(Api(actor).patch(path, {"role": "officer"})) == expected
        assert error(Api(actor).delete(path)) == expected
    assert error(leader.delete("nope/members/x")) == (404, "clan_not_found")


def test_kicked_members_can_come_back(clan):
    user = add_user(clan)
    Api(leader_of(clan)).delete(f"alpha/members/{user.username}")
    assert Api(user).post("alpha/join").status_code == 201


def test_every_write_is_refused_in_a_suspended_clan(clan):
    member = add_user(clan).username
    Clan.objects.filter(pk=clan.pk).update(status="suspended")
    api = Api(leader_of(clan))
    for res in (
        api.patch(f"alpha/members/{member}", {"role": "officer"}),
        api.delete(f"alpha/members/{member}"),
        api.post("alpha/bans", {"username": member}),
        api.delete(f"alpha/bans/{member}"),
        api.post("alpha/transfer", {"username": member}),
        api.delete("alpha", {"confirm_name": clan.name}),
    ):
        assert error(res) == (403, "clan_suspended")
    assert api.get("alpha/bans").status_code == 200
