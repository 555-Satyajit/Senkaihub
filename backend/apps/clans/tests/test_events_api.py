import pytest

from apps.clans.events import record_event
from apps.clans.models import ClanEvent, ClanRole
from apps.clans.safety_services import suspend_clan, unsuspend_clan
from apps.clans.schemas import EventKind
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
Kind = ClanEvent.Kind


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


def test_who_may_read_the_log(clan):
    record_event(clan, Kind.UPDATED)
    for user, expected in {
        add_user(clan): (403, "insufficient_role"),
        UserFactory(): (403, "not_a_member"),
        None: (401, "not_authenticated"),
    }.items():
        assert error(Api(user).get("alpha/events")) == expected
    assert len(Api(add_user(clan, ClanRole.OFFICER)).get("alpha/events").json()["items"]) == 1


def test_an_entry_shows_only_safe_details(clan):
    leader, member = leader_of(clan), add_user(clan)
    record_event(
        clan,
        Kind.ROLE_CHANGED,
        actor=leader,
        target=member,
        details={"from": "member", "to": "officer"},
    )
    record_event(clan, Kind.POST_REMOVED, actor=leader, target=member, details={"post": "secret"})
    response = Api(leader).get("alpha/events")
    removed, changed = response.json()["items"]
    assert (changed["actor"], changed["target"]) == (leader.username, member.username)
    assert changed["role"] == "officer"
    assert removed["kind"] == "post_removed"
    assert b"secret" not in response.content


def test_admins_are_not_named(clan):
    admin = UserFactory(username="the-admin")
    suspend_clan(clan.pk, by=admin)
    unsuspend_clan(clan.pk, by=admin)
    response = Api(leader_of(clan)).get("alpha/events")
    assert [item["kind"] for item in response.json()["items"]] == ["unsuspended", "suspended"]
    assert b"the-admin" not in response.content


def test_pages(clan):
    made = [record_event(clan, Kind.UPDATED).pk for _ in range(25)]
    record_event(make_clan(), Kind.UPDATED)
    api = Api(leader_of(clan))
    first = api.get("alpha/events").json()
    second = api.get("alpha/events", cursor=first["next_cursor"]).json()
    assert [item["id"] for item in first["items"] + second["items"]] == made[::-1]
    assert second["next_cursor"] is None


def test_every_kind_can_be_shown():
    assert set(EventKind.__args__) == set(Kind.values)
