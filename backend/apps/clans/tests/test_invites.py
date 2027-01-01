from datetime import timedelta

import pytest
from django.utils import timezone

from apps.clans.models import (
    Clan,
    ClanBan,
    ClanEvent,
    ClanInvite,
    ClanMembership,
    ClanRole,
)
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.notifications.models import Notification
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
LINK = {"expires_in_days": 7, "max_uses": 1}


@pytest.fixture
def clan():
    return make_clan(slug="alpha", join_policy=Clan.JoinPolicy.INVITE)


@pytest.fixture
def leader(clan):
    return Api(leader_of(clan))


def invite(api: Api, body: dict) -> dict:
    response = api.post("alpha/invites", body)
    assert response.status_code == 201, response.json()
    return response.json()


def accept(user, code: str):
    return Api(user).post(f"invites/{code}/accept")


def members(clan) -> int:
    clan.refresh_from_db()
    assert clan.member_count == clan.memberships.count()
    return clan.member_count


def test_link_lets_someone_into_an_invite_only_clan(clan, leader):
    code = invite(leader, LINK)["code"]
    user = UserFactory()
    assert error(Api(user).post("alpha/join")) == (403, "invite_only")
    response = accept(user, code)
    assert response.status_code == 200
    assert response.json()["viewer"]["role"] == "member"
    assert members(clan) == 2
    assert error(accept(user, code)) == (409, "already_in_clan")
    assert error(accept(UserFactory(), code)) == (410, "invite_expired")


def test_link_works_as_often_as_it_says(clan, leader):
    code = invite(leader, {"expires_in_days": 1, "max_uses": 2})["code"]
    assert [accept(UserFactory(), code).status_code for _ in range(3)] == [200, 200, 410]


def test_direct_invite_is_for_one_person(clan, leader):
    user = UserFactory()
    data = invite(leader, {"username": user.username.upper()})
    assert data["invitee"]["username"] == user.username
    assert error(accept(UserFactory(), data["code"])) == (403, "not_your_invite")
    assert accept(user, data["code"]).status_code == 200
    assert ClanInvite.objects.get().uses == 1


def test_direct_invite_lasts_seven_days_and_notifies(
    clan, leader, django_capture_on_commit_callbacks
):
    user = UserFactory()
    with django_capture_on_commit_callbacks(execute=True):
        code = invite(leader, {"username": user.username})["code"]
    made = ClanInvite.objects.get()
    assert timedelta(days=6, hours=23) < made.expires_at - timezone.now() <= timedelta(days=7)
    notification = Notification.objects.get()
    assert (notification.recipient, notification.kind) == (user, "clan_invited")
    assert notification.data == {"invite_code": code}


@pytest.mark.parametrize(
    "changes",
    [{"expires_at": timezone.now() - timedelta(seconds=1)}, {"revoked_at": timezone.now()}],
)
def test_closed_invites_are_410(clan, leader, changes):
    code = invite(leader, LINK)["code"]
    ClanInvite.objects.update(**changes)
    assert Api().get(f"invites/{code}").json()["valid"] is False
    assert error(accept(UserFactory(), code)) == (410, "invite_expired")


def test_an_invite_doesnt_skip_bans_the_limit_or_the_one_clan_rule(clan, leader, settings):
    code = invite(leader, {"expires_in_days": 7, "max_uses": 5})["code"]
    banned = UserFactory()
    ClanBan.objects.create(clan=clan, user=banned)
    assert error(accept(banned, code)) == (403, "banned_from_clan")
    assert error(accept(leader_of(make_clan()), code)) == (409, "already_in_clan")
    settings.CLAN_MAX_MEMBERS = 1
    assert error(accept(UserFactory(), code)) == (409, "clan_full")
    assert ClanInvite.objects.get().uses == 0  # refused attempts don't count
    assert members(clan) == 1


def test_who_can_be_invited(clan, leader):
    member, banned, invited = add_user(clan), UserFactory(), UserFactory()
    ClanBan.objects.create(clan=clan, user=banned)
    invite(leader, {"username": invited.username})
    for username, expected in {
        member.username: (409, "already_in_clan"),
        banned.username: (403, "banned_from_clan"),
        invited.username: (409, "already_invited"),
        "nobody-here": (404, "member_not_found"),
    }.items():
        assert error(leader.post("alpha/invites", {"username": username})) == expected
    # Someone in another clan may be asked over; they have to leave it before accepting.
    other = leader_of(make_clan())
    assert leader.post("alpha/invites", {"username": other.username}).status_code == 201


def test_someone_can_be_invited_again_after_the_first_one_ran_out(clan, leader):
    user = UserFactory()
    invite(leader, {"username": user.username})
    ClanInvite.objects.update(expires_at=timezone.now() - timedelta(days=1))
    code = invite(leader, {"username": user.username})["code"]
    assert accept(user, code).status_code == 200


def test_declining_stops_new_invites_for_a_week(clan, leader):
    user = UserFactory()
    for _ in range(2):  # again once the week is over
        code = invite(leader, {"username": user.username})["code"]
        assert Api(user).post(f"invites/{code}/decline").status_code == 204
        response = leader.post("alpha/invites", {"username": user.username})
        assert error(response) == (429, "reinvite_too_soon")
        ClanEvent.objects.update(created_at=timezone.now() - timedelta(days=7, seconds=1))
    other = make_clan(slug="beta")  # another clan may still ask
    response = Api(leader_of(other)).post("beta/invites", {"username": user.username})
    assert response.status_code == 201


def test_inviting_again_updates_the_one_notification(
    clan, leader, django_capture_on_commit_callbacks
):
    user = UserFactory()

    def invite_again() -> Notification:
        """Invite, check there is one notification with the newest code, and revoke."""
        with django_capture_on_commit_callbacks(execute=True):
            made = invite(leader, {"username": user.username})
        assert leader.delete(f"alpha/invites/{made['id']}").status_code == 204
        notification = Notification.objects.get(recipient=user)
        assert notification.data == {"invite_code": made["code"]}
        return notification

    invite_again()
    Notification.objects.update(read_at=timezone.now())
    assert invite_again().read_at is not None  # already told today
    Notification.objects.update(created_at=timezone.now() - timedelta(days=2))
    shown = invite_again()
    assert shown.read_at is None
    assert timezone.now() - shown.created_at < timedelta(minutes=1)


@pytest.mark.parametrize("ban", [False, True])
def test_kicked_officers_cannot_return_with_their_own_link(clan, leader, ban):
    officer = add_user(clan, ClanRole.OFFICER)
    own, kept = invite(Api(officer), LINK)["code"], invite(leader, LINK)["code"]
    if ban:
        response = leader.post("alpha/bans", {"username": officer.username})
    else:
        response = leader.delete(f"alpha/members/{officer.username}")
    assert response.status_code < 300
    assert error(accept(UserFactory(), own)) == (410, "invite_expired")
    assert accept(UserFactory(), kept).status_code == 200


def test_open_invites_are_limited(clan, leader, settings):
    settings.CLAN_MAX_OPEN_INVITES = 2
    first = invite(leader, LINK)
    invite(leader, LINK)
    assert error(leader.post("alpha/invites", LINK)) == (409, "too_many_invites")
    assert leader.delete(f"alpha/invites/{first['id']}").status_code == 204
    invite(leader, LINK)


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"max_uses": 1},
        {"expires_in_days": 2, "max_uses": 1},
        {"expires_in_days": 7, "max_uses": 51},
        {"username": "someone", "max_uses": 1},
    ],
)
def test_invalid_bodies(clan, leader, body):
    assert leader.post("alpha/invites", body).status_code == 422


def test_only_members_who_may_invite_manage_invites(clan, leader):
    made = invite(leader, LINK)
    for user, status in ((add_user(clan), 403), (UserFactory(), 403), (None, 401)):
        api = Api(user)
        assert api.get("alpha/invites").status_code == status
        assert api.post("alpha/invites", LINK).status_code == status
        assert api.delete(f"alpha/invites/{made['id']}").status_code == status
    officer = Api(add_user(clan, ClanRole.OFFICER))
    assert [row["code"] for row in officer.get("alpha/invites").json()] == [made["code"]]


def test_revoking(clan, leader):
    made = invite(leader, LINK)
    other = make_clan(slug="beta")
    assert error(Api(leader_of(other)).delete(f"beta/invites/{made['id']}")) == (
        404,
        "invite_not_found",
    )
    for _ in range(2):  # the second time changes nothing
        assert leader.delete(f"alpha/invites/{made['id']}").status_code == 204
    assert leader.get("alpha/invites").json() == []
    kinds = clan.events.order_by("pk").values_list("kind", flat=True)
    assert list(kinds) == [ClanEvent.Kind.INVITE_CREATED, ClanEvent.Kind.INVITE_REVOKED]
    assert made["code"] not in str(list(clan.events.values()))


def test_only_the_invitee_can_decline(clan, leader):
    user = UserFactory()
    code = invite(leader, {"username": user.username})["code"]
    link = invite(leader, LINK)["code"]
    assert error(Api(UserFactory()).post(f"invites/{code}/decline")) == (403, "not_your_invite")
    assert error(Api(user).post(f"invites/{link}/decline")) == (403, "not_your_invite")
    assert Api(user).post(f"invites/{code}/decline").status_code == 204
    assert error(accept(user, code)) == (410, "invite_expired")


def test_preview(clan, leader):
    user = UserFactory()
    link = invite(leader, LINK)["code"]
    direct = invite(leader, {"username": user.username})["code"]

    def seen(viewer, code):
        data = Api(viewer).get(f"invites/{code}").json()
        assert data["clan"]["slug"] == "alpha"
        return data["valid"], data["is_direct"], data["for_you"]

    assert seen(None, link) == (True, False, True)
    assert seen(None, direct) == (True, True, None)
    assert seen(user, direct) == (True, True, True)
    assert seen(UserFactory(), direct) == (True, True, False)


def test_invites_of_hidden_clans_and_unknown_codes_are_404(clan, leader):
    code = invite(leader, LINK)["code"]
    Clan.objects.update(status=Clan.Status.SUSPENDED)
    user = UserFactory()
    for path in (code, "unknown", "a%00b"):
        assert error(Api(user).get(f"invites/{path}")) == (404, "invite_not_found")
        assert error(Api(user).post(f"invites/{path}/accept")) == (404, "invite_not_found")
    Clan.objects.update(status=Clan.Status.DISBANDED)
    assert error(Api().get(f"invites/{code}")) == (404, "invite_not_found")


def test_joining_another_way_or_being_banned_closes_the_invite(clan, leader):
    joined, banned = UserFactory(), UserFactory()
    for user in (joined, banned):
        invite(leader, {"username": user.username})
    Clan.objects.update(join_policy=Clan.JoinPolicy.OPEN)
    Api(joined).post("alpha/join")
    leader.post("alpha/bans", {"username": banned.username})
    assert leader.get("alpha/invites").json() == []


def test_deleting_the_inviter_keeps_the_invite_working(clan, leader):
    officer = add_user(clan, ClanRole.OFFICER)
    code = invite(Api(officer), LINK)["code"]
    officer.delete()
    user = UserFactory()
    assert accept(user, code).status_code == 200
    assert ClanMembership.objects.filter(clan=clan, user=user).exists()
