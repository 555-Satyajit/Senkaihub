from datetime import timedelta

import pytest
from django.utils import timezone

from apps.clans import services
from apps.clans.models import ClanEvent
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import ClanFactory, add_user, leader_of, make_clan
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(name="Alpha", slug="alpha", tag="ALP", motto="Old")


@pytest.fixture
def leader(clan):
    return Api(leader_of(clan))


def test_partial_edit(clan, leader):
    res = leader.patch("alpha", {"name": "Beta & Co", "join_policy": "open", "motto": "Old"})
    assert res.status_code == 200
    data = res.json()
    # The address and tag stay the same after a rename.
    assert (data["name"], data["slug"], data["tag"]) == ("Beta & Co", "alpha", "ALP")
    assert (data["join_policy"], data["motto"]) == ("open", "Old")
    event = ClanEvent.objects.get()
    assert (event.kind, event.details) == ("updated", {"fields": ["join_policy", "name"]})


def test_nothing_changed_records_nothing(clan, leader):
    assert leader.patch("alpha", {"motto": " Old "}).status_code == 200
    assert leader.patch("alpha", {}).status_code == 200
    assert not ClanEvent.objects.exists()


def test_slug_and_tag_never_change(clan, leader):
    leader.patch("alpha", {"tag": "NEW", "slug": "new-slug", "motto": "New"})
    clan.refresh_from_db()
    assert (clan.slug, clan.tag, clan.motto) == ("alpha", "ALP", "New")


def test_role_titles_are_replaced_as_a_whole(clan, leader):
    leader.patch("alpha", {"role_titles": {"leader": "King", "member": "Knight"}})
    data = leader.patch("alpha", {"role_titles": {"leader": "Queen", "member": ""}}).json()
    assert data["role_titles"] == {"leader": "Queen"}


@pytest.mark.parametrize(
    ("role", "allowed"), [("co_leader", True), ("officer", False), ("member", False)]
)
def test_who_may_edit(clan, role, allowed):
    res = Api(add_user(clan, role)).patch("alpha", {"motto": "New"})
    if allowed:
        assert res.status_code == 200
    else:
        assert error(res) == (403, "insufficient_role")


def test_outsiders(clan):
    change = {"motto": "New"}
    assert error(Api().patch("alpha", change)) == (401, "not_authenticated")
    assert error(Api(UserFactory()).patch("alpha", change)) == (403, "not_a_member")
    assert error(Api(add_user(make_clan(), "co_leader")).patch("alpha", change)) == (
        403,
        "not_a_member",
    )
    assert error(Api(UserFactory()).patch("nope", change)) == (404, "clan_not_found")


def test_suspended_clan_cannot_be_edited(clan, leader):
    clan.status = "suspended"
    clan.save()
    assert error(leader.patch("alpha", {"motto": "New"})) == (403, "clan_suspended")


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"name": "x"}, (400, "invalid_name")),
        ({"motto": "fuck"}, (400, "not_allowed")),
        ({"name": None}, (422, "validation_error")),
        ({"focus": "singing"}, (422, "validation_error")),
    ],
)
def test_validation(clan, leader, change, code):
    assert error(leader.patch("alpha", change)) == code


def test_name_taken(clan, leader, monkeypatch):
    ClanFactory(name="Beta")
    assert error(leader.patch("alpha", {"name": "BETA"})) == (409, "name_taken")
    # The same when the other clan commits right after the check.
    monkeypatch.setattr(services, "_check_name_free", lambda name, clan=None: None)
    assert error(leader.patch("alpha", {"name": "BETA"})) == (409, "name_taken")


def test_own_name_in_another_case_and_released_names_are_free(clan, leader):
    assert leader.patch("alpha", {"name": "ALPHA"}).json()["name"] == "ALPHA"
    ClanFactory(name="Beta", status="disbanded", disbanded_at=timezone.now() - timedelta(days=91))
    assert leader.patch("alpha", {"name": "Beta"}).status_code == 200
