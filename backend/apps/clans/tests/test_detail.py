from datetime import timedelta

import pytest
from django.utils import timezone

from apps.clans.models import ClanApplication, ClanMembership
from apps.clans.permissions import permissions_for
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

OUTSIDER = {"role": None, "permissions": [], "has_pending_application": False}


@pytest.fixture
def clan():
    return make_clan(name="Alpha", slug="alpha", tag="ALP")


def _viewer(user=None):
    return Api(user).get("alpha").json()["viewer"]


def test_viewer_for_outsiders_and_applicants(clan):
    applicant = UserFactory()
    ClanApplication.objects.create(clan=clan, user=applicant)
    assert _viewer() == OUTSIDER
    assert _viewer(UserFactory()) == OUTSIDER
    assert _viewer(add_user(make_clan())) == OUTSIDER  # someone in another clan
    assert _viewer(applicant) == {**OUTSIDER, "has_pending_application": True}


@pytest.mark.parametrize("role", ["leader", "co_leader", "officer", "member"])
def test_viewer_for_each_role(clan, role):
    user = leader_of(clan) if role == "leader" else add_user(clan, role)
    assert _viewer(user) == {
        "role": role,
        "permissions": permissions_for(role),
        "has_pending_application": False,
    }


def test_expired_and_closed_applications_are_not_pending(clan):
    user = UserFactory()
    application = ClanApplication.objects.create(clan=clan, user=user)
    ClanApplication.objects.update(created_at=timezone.now() - timedelta(days=15))
    assert not _viewer(user)["has_pending_application"]
    assert Api(user).get("me").json()["pending_applications"] == []
    application.created_at, application.status = timezone.now(), "rejected"
    application.save()
    assert not _viewer(user)["has_pending_application"]


def test_missing_and_disbanded_clans_are_not_found(clan):
    assert error(Api().get("nope")) == (404, "clan_not_found")
    clan.status = "disbanded"
    clan.save()
    for path in ("alpha", "alpha/members"):
        assert error(Api(leader_of(clan)).get(path)) == (404, "clan_not_found")


def test_suspended_clan_is_read_only_for_members_and_hidden_from_others(clan):
    clan.status = "suspended"
    clan.save()
    for path in ("alpha", "alpha/members"):
        assert error(Api().get(path)) == (404, "clan_not_found")
        assert error(Api(UserFactory()).get(path)) == (404, "clan_not_found")
        assert Api(leader_of(clan)).get(path).status_code == 200
    assert _viewer(leader_of(clan)) == {**OUTSIDER, "role": "leader"}


def test_members_are_ordered_by_role_then_time(clan):
    clan.role_titles = {"officer": "Captain"}
    clan.save()
    names = ["late", "early", "off", "co"]
    roles = ["member", "member", "officer", "co_leader"]
    for name, role in zip(names, roles, strict=True):
        add_user(clan, role, username=name)
    ClanMembership.objects.filter(user__username="early").update(
        joined_at=timezone.now() - timedelta(days=1)
    )
    members = Api().get("alpha/members").json()
    assert [(m["username"], m["role"], m["title"]) for m in members] == [
        (leader_of(clan).username, "leader", "Leader"),
        ("co", "co_leader", "Co-leader"),
        ("off", "officer", "Captain"),
        ("early", "member", "Member"),
        ("late", "member", "Member"),
    ]
    assert set(members[0]) == {
        "username", "display_name", "avatar_url", "role", "title", "joined_at",
        "muted_until",
    }  # fmt: skip


def test_members_run_constant_queries(clan, django_assert_num_queries):
    api = Api()
    api.get("alpha/members")
    for _ in range(5):
        add_user(clan)
    with django_assert_num_queries(2):
        assert len(api.get("alpha/members").json()) == 6


def test_me(clan):
    assert error(Api().get("me")) == (401, "not_authenticated")

    user = UserFactory()
    ClanApplication.objects.create(clan=clan, user=user)
    data = Api(user).get("me").json()
    assert data["clan"] is None
    assert data["pending_applications"][0]["clan"] == {
        "slug": "alpha", "name": "Alpha", "tag": "ALP", "crest_url": "",
    }  # fmt: skip

    data = Api(leader_of(clan)).get("me").json()
    assert (data["clan"]["slug"], data["clan"]["viewer"]["role"]) == ("alpha", "leader")
    assert data["pending_applications"] == []


def test_a_clan_whose_leader_deleted_their_account_still_opens(clan):
    add_user(clan)  # with nobody left, the clan would be disbanded
    leader_of(clan).delete()
    assert Api().get("alpha").json()["leader"] is None
