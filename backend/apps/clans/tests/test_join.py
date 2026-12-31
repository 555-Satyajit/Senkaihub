from datetime import timedelta

import pytest
from django.utils import timezone

from apps.clans import membership_services
from apps.clans.models import Clan, ClanApplication, ClanBan, ClanEvent, ClanMembership
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import ClanMembershipFactory, add_user, leader_of, make_clan
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return UserFactory()


def _apply(user, clan=None, **data):
    clan = clan or make_clan()
    return Api(user).post(f"{clan.slug}/join", data)


def test_open_clan_is_joined_at_once(user):
    clan = make_clan(join_policy="open")
    elsewhere = ClanApplication.objects.create(clan=make_clan(), user=user)
    here = ClanApplication.objects.create(clan=clan, user=user)  # from before the clan opened up
    res = _apply(user, clan)
    assert (res.status_code, res.json()) == (200, {"status": "joined"})
    assert ClanMembership.objects.get(user=user).role == "member"
    clan.refresh_from_db()
    assert clan.member_count == clan.memberships.count() == 2
    for application in (elsewhere, here):
        application.refresh_from_db()
        assert application.status == "cancelled"
    event = ClanEvent.objects.get()
    assert (event.kind, event.actor, event.target) == ("joined", user, user)


def test_approval_clan_gets_an_application(user):
    clan = make_clan()
    res = _apply(user, clan, message="  Hi <b>all</b> & co ")
    assert (res.status_code, res.json()) == (201, {"status": "pending"})
    application = ClanApplication.objects.get()
    assert (application.message, application.status) == ("Hi all & co", "pending")
    assert not ClanMembership.objects.filter(user=user).exists()
    assert Api(user).get(clan.slug).json()["viewer"]["has_pending_application"]


def test_message_is_limited(user):
    assert _apply(user, message="x" * 300).status_code == 201
    res = _apply(user, message="x" * 301)
    assert error(res) == (422, "validation_error")
    assert list(res.json()["fields"]) == ["message"]


def test_auth():
    assert error(_apply(None)) == (401, "not_authenticated")
    assert error(_apply(UserFactory(onboarded_at=None))) == (403, "onboarding_required")


def test_invite_only(user):
    assert error(_apply(user, make_clan(join_policy="invite"))) == (403, "invite_only")


@pytest.mark.parametrize("policy", ["open", "approval", "invite"])
def test_banned(user, policy):
    clan = make_clan(join_policy=policy)
    ClanBan.objects.create(clan=clan, user=user)
    assert error(_apply(user, clan)) == (403, "banned_from_clan")


@pytest.mark.parametrize("policy", ["open", "approval"])
def test_already_in_a_clan(policy):
    clan = make_clan(join_policy=policy)
    for user in (add_user(clan), add_user(make_clan())):
        assert error(_apply(user, clan)) == (409, "already_in_clan")


@pytest.mark.parametrize("policy", ["open", "approval"])
def test_full_clan(user, policy, settings):
    settings.CLAN_MAX_MEMBERS = 2
    clan = make_clan(join_policy=policy)
    add_user(clan)
    assert error(_apply(user, clan)) == (409, "clan_full")


@pytest.mark.parametrize("status", ["disbanded", "suspended"])
def test_hidden_clans_cannot_be_joined(user, status):
    clan = make_clan(join_policy="open", status=status)
    assert error(_apply(user, clan)) == (404, "clan_not_found")
    assert error(Api(user).post("nope/join")) == (404, "clan_not_found")


def test_already_applied(user):
    clan = make_clan()
    _apply(user, clan)
    assert error(_apply(user, clan)) == (409, "already_applied")


def test_too_many_applications(user):
    clans = [make_clan() for _ in range(3)]
    for clan in clans:
        assert _apply(user, clan).status_code == 201
    assert error(_apply(user)) == (409, "too_many_applications")
    # One hidden by a suspension can't be seen, so it doesn't use up a place.
    Clan.objects.filter(pk=clans[0].pk).update(status="suspended")
    assert _apply(user).status_code == 201


def test_expired_applications_count_nowhere(user):
    clan = make_clan()
    for target in (clan, make_clan(), make_clan()):
        _apply(user, target)
    ClanApplication.objects.update(created_at=timezone.now() - timedelta(days=14, minutes=1))
    assert _apply(user, clan).status_code == 201
    assert sorted(clan.applications.values_list("status", flat=True)) == ["expired", "pending"]


def test_reapplying_after_a_rejection_has_to_wait(user):
    clan = make_clan()
    rejected = ClanApplication.objects.create(
        clan=clan, user=user, status="rejected", decided_at=timezone.now() - timedelta(hours=23)
    )
    assert error(_apply(user, clan)) == (429, "reapply_too_soon")
    assert _apply(user).status_code == 201  # other clans are fine
    rejected.decided_at = timezone.now() - timedelta(hours=25)
    rejected.save()
    assert _apply(user, clan).status_code == 201


def test_cancel_application(user):
    clan = make_clan()
    assert error(Api(user).delete(f"{clan.slug}/application")) == (404, "application_not_found")
    _apply(user, clan)
    # Still possible while the clan is suspended and hidden.
    Clan.objects.filter(pk=clan.pk).update(status="suspended")
    assert Api(user).delete(f"{clan.slug}/application").status_code == 204
    assert ClanApplication.objects.get().status == "cancelled"
    assert error(Api(user).delete(f"{clan.slug}/application")) == (404, "application_not_found")
    assert error(Api(user).delete("nope/application")) == (404, "clan_not_found")
    Clan.objects.filter(pk=clan.pk).update(status="active")
    assert _apply(user, clan).status_code == 201


def _add_member_error(clan, user):
    with pytest.raises(RuleViolation) as caught:
        membership_services.add_member(clan, user)
    return caught.value.code


def test_add_member_checks_everything_itself(user, settings):
    """Invites will call it directly, with a clan they loaded before it was locked."""
    clan = make_clan(join_policy="invite")
    rows = Clan.objects.filter(pk=clan.pk)
    for status, code in (("disbanded", "clan_not_found"), ("suspended", "clan_suspended")):
        rows.update(status=status)
        assert _add_member_error(clan, user) == code
    rows.update(status="active")
    assert _add_member_error(clan, leader_of(clan)) == "already_in_clan"
    settings.CLAN_MAX_MEMBERS = 1
    assert _add_member_error(clan, user) == "clan_full"
    settings.CLAN_MAX_MEMBERS = 50
    ban = ClanBan.objects.create(clan=clan, user=user)
    assert _add_member_error(clan, user) == "banned_from_clan"
    ban.delete()
    assert membership_services.add_member(clan, user).clan == clan


def test_add_member_turns_a_lost_race_into_already_in_clan(user, monkeypatch):
    ClanMembershipFactory(user=user)
    monkeypatch.setattr(membership_services, "check_has_no_clan", lambda user: None)
    clan = make_clan()
    assert _add_member_error(clan, user) == "already_in_clan"
    clan.refresh_from_db()
    assert clan.member_count == 1
