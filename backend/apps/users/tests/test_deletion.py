"""Asking to delete an account, and changing one's mind. Who sees what of it is in
test_who_sees_what.py."""

from datetime import timedelta

import pytest
from allauth.headless.socialaccount.internal import complete_login
from allauth.socialaccount.adapter import get_adapter
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.chat.tests.helpers import ChatApi, main_room, say
from apps.clans.models import Clan, ClanBan
from apps.clans.tests.api_client import Api
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.flags.models import FeatureFlag
from apps.notifications.models import Notification, PushSubscription
from apps.users.models import Follow, User
from apps.users.session_services import sign_out_everywhere
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

URL = "/api/users/me/deletion"


def _client(user) -> Client:
    client = Client()
    client.force_login(User.objects.get(pk=user.pk))  # as signing in does, with the saved row
    return client


def _ask(user, name: str | None = None):
    return _client(user).post(
        URL, {"confirm_username": name or user.username}, content_type="application/json"
    )


def _asked_days_ago(days: int, **fields) -> User:
    return UserFactory(deletion_requested_at=timezone.now() - timedelta(days=days), **fields)


def test_it_needs_the_exact_username():
    user = UserFactory(username="rin")
    response = _ask(user, "Rin")
    assert (response.status_code, response.json()["code"]) == (400, "username_mismatch")
    user.refresh_from_db()
    assert user.deletion_requested_at is None
    assert Client().post(URL, {}, content_type="application/json").status_code == 401


def test_an_account_to_be_erased_can_not_ask_for_its_data():
    user = _asked_days_ago(1)
    assert _client(user).post("/api/exports/").status_code == 403


def test_every_sign_in_and_popup_ends():
    user, other = UserFactory(), UserFactory()
    phone, laptop, others = _client(user), _client(user), _client(other)
    for owner in (user, other):
        PushSubscription.objects.create(
            user=owner,
            endpoint=f"https://push.test/{owner.pk}",
            p256dh="p",
            auth="a",
            session_expires_at=timezone.now() + timedelta(days=1),
        )
    response = laptop.post(
        URL, {"confirm_username": user.username}, content_type="application/json"
    )
    assert response.status_code == 204
    assert [c.get("/api/users/me").status_code for c in (phone, laptop, others)] == [401, 401, 200]
    assert [s.user for s in PushSubscription.objects.all()] == [other]


def test_signing_out_everywhere_does_not_read_the_sessions_of_others(django_assert_num_queries):
    user = UserFactory()
    with CaptureQueriesContext(connection) as alone:
        sign_out_everywhere(user)
    for _ in range(3):
        _client(UserFactory())
    with django_assert_num_queries(len(alone)) as captured:
        sign_out_everywhere(user)
    assert not any("django_session" in query["sql"] for query in captured)


def test_old_sessions_stay_ended_after_keeping_it():
    user = UserFactory()
    old = _client(user)
    _ask(user)
    new = _client(User.objects.get(pk=user.pk))
    assert new.delete(URL).status_code == 200
    assert new.get("/api/users/me").status_code == 200
    assert old.get("/api/users/me").status_code == 401


def test_while_it_is_switched_off_an_account_can_still_be_kept():
    FeatureFlag.objects.create(key="account.deletion", name="Delete account", is_enabled=False)
    user = UserFactory()
    refused = _ask(user)
    assert (refused.status_code, refused.json()["code"]) == (400, "FEATURE_DISABLED")
    user.refresh_from_db()
    assert user.deletion_requested_at is None
    assert _client(_asked_days_ago(3)).delete(URL).status_code == 200


def test_signing_in_again_only_offers_to_keep_it():
    user = UserFactory()
    _ask(user)
    client = _client(user)
    me = client.get("/api/users/me").json()
    assert me["needs_onboarding"] is True
    user.refresh_from_db()
    assert user.erased_from == user.deletion_requested_at + timedelta(days=30)
    assert me["erased_from"][:19] == user.erased_from.isoformat()[:19]
    refused = client.get("/api/posts/saved")
    assert (refused.status_code, refused.json()["code"]) == (403, "onboarding_required")

    kept = client.delete(URL)
    assert (kept.status_code, kept.json()["erased_from"]) == (200, None)
    assert kept.json()["needs_onboarding"] is False
    assert client.get("/api/posts/saved").status_code == 200
    assert client.delete(URL).status_code == 200  # twice is fine


def test_it_can_be_kept_on_day_29_and_not_on_day_31():
    assert _client(_asked_days_ago(29)).delete(URL).status_code == 200
    late = _asked_days_ago(31)
    response = _client(late).delete(URL)
    assert (response.status_code, response.json()["code"]) == (409, "deletion_final")
    late.refresh_from_db()
    assert late.deletion_requested_at is not None


def test_asking_twice_does_not_start_the_days_again():
    from apps.users.deletion_services import request_deletion

    user = _asked_days_ago(10)
    before = user.deletion_requested_at
    request_deletion(user, confirm_username=user.username)
    user.refresh_from_db()
    assert user.deletion_requested_at == before


def test_signing_in_with_google_ends_after_the_30_days(rf):
    user = _asked_days_ago(31)
    account = SocialAccount.objects.create(user=user, provider="google", uid="google-77")
    request = rf.get("/")
    request.session = Client().session
    login = SocialLogin(
        user=User(email=user.email), account=SocialAccount(provider="google", uid="google-77")
    )
    login.state = {"process": "login", "next": "https://senkai.test/login"}
    assert "error=account_deleted" in complete_login(request, login)["Location"]

    in_time = SocialLogin(user=_asked_days_ago(29), account=account)
    get_adapter().pre_social_login(request, in_time)  # doesn't refuse


def test_keeping_it_never_unlocks_a_locked_account():
    from apps.users.deletion_services import keep_account

    user = _asked_days_ago(3, is_active=False)
    assert _client(user).delete(URL).status_code == 401
    keep_account(user)
    user.refresh_from_db()
    assert (user.is_active, user.deletion_requested_at) == (False, None)


def test_a_leader_hands_over_or_disbands_first():
    clan = make_clan(name="Alpha")
    leader, heir = leader_of(clan), add_user(clan)
    refused = _ask(leader)
    assert (refused.status_code, refused.json()["code"]) == (409, "leads_a_clan")
    assert "Alpha" in refused.json()["message"]
    assert _client(leader).get("/api/users/me").status_code == 200  # still signed in
    Api(leader).post(f"{clan.slug}/transfer", {"username": heir.username})
    assert _ask(leader).status_code == 204


def test_the_leader_of_a_suspended_clan_can_go():
    clan = make_clan(status=Clan.Status.SUSPENDED)
    assert _ask(leader_of(clan)).status_code == 204


def test_a_member_keeps_their_seat_but_nobody_sees_them():
    clan = make_clan()
    leader, member = leader_of(clan), add_user(clan, username="leaving")
    ClanBan.objects.create(clan=clan, user=UserFactory(), banned_by=member)
    room = main_room(clan)
    said = say(room, member, "goodbye")
    say(room, leader, "what?", reply_to=said)
    chat, api = ChatApi(leader), Api(leader)

    def shown():
        pages = [
            chat.messages(room.pk),
            chat.rooms(clan),
            api.get(f"{clan.slug}/members"),
            api.get(f"{clan.slug}/bans"),
            api.get(clan.slug),
        ]
        assert {page.status_code for page in pages} == {200}
        return [b"leaving" in p.content or b"goodbye" in p.content for p in pages]

    assert shown() == [True, True, True, True, False]
    assert _ask(member).status_code == 204
    assert shown() == [False] * 5
    answer = api.post(f"{clan.slug}/transfer", {"username": "leaving"})
    assert answer.status_code == 404

    _client(member).delete(URL)
    assert shown() == [True, True, True, True, False]
    assert clan.memberships.filter(user=member).exists()


def test_their_name_leaves_the_bell_and_the_followers():
    user, fan = UserFactory(username="leaving"), UserFactory()
    Follow.objects.create(follower=user, following=fan)
    Notification.objects.create(recipient=fan, actor=user, kind=Notification.Kind.FOLLOW)
    client = _client(fan)

    def shown():
        pages = [client.get("/api/notifications/"), client.get("/api/users/me/followers")]
        assert {page.status_code for page in pages} == {200}
        return [b"leaving" in page.content for page in pages]

    assert shown() == [True, True]
    _ask(user)
    assert shown() == [False, False]
    _client(user).delete(URL)
    assert shown() == [True, True]
