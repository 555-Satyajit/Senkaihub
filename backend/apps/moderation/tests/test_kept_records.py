"""Deleting an account doesn't wipe a ban: what is kept, and what it does when they come back."""

from datetime import date, timedelta

import pytest
from allauth.core import context
from allauth.headless.socialaccount.internal import complete_login
from allauth.socialaccount.adapter import get_adapter
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.cookie import CookieStorage
from django.contrib.sessions.backends.db import SessionStore
from django.utils import timezone

from apps.moderation import kept_records
from apps.moderation.models import KeptRecord, Strike
from apps.moderation.strike_services import issue_strike, revoke_strike
from apps.moderation.tasks import purge_kept_records_task
from apps.users.models import User
from apps.users.services import AccountRefused, complete_onboarding
from apps.users.tasks import erase_deleted_accounts_task
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

UID = "1234567890"


def _member(**fields) -> User:
    user = UserFactory(**fields)
    SocialAccount.objects.create(user=user, provider="google", uid=UID)
    return user


def _erase(user) -> None:
    asked = timezone.now() - timedelta(days=31)
    User.objects.filter(pk=user.pk).update(deletion_requested_at=asked)
    assert erase_deleted_accounts_task() == 1


def _sign_up(rf, uid: str = UID) -> User | None:
    """Google sends somebody back whom we don't know."""
    request = rf.get("/")
    request.session, request.user = SessionStore(), AnonymousUser()
    request._messages = CookieStorage(request)
    provider = get_adapter().get_provider(request, "google")
    answer = {"sub": uid, "email": f"{uid}@example.com", "email_verified": True, "name": "Rin"}
    login = provider.sociallogin_from_response(request, answer)
    login.state = {"process": "login", "next": "https://senkai.test/login"}
    with context.request_context(request):
        response = complete_login(request, login)
    user = User.objects.filter(socialaccount__uid=uid).first()
    assert user or "error=account_locked" in response["Location"]
    return user


def test_nothing_is_kept_of_somebody_without_a_ban():
    user = _member(apex_banned_until=timezone.now() - timedelta(days=1))
    strike = issue_strike(user, "nsfw", by=None)
    Strike.objects.filter(pk=strike.pk).update(expires_at=timezone.now())
    revoke_strike(issue_strike(user, "stolen_art", by=None), by=None)
    _erase(user)
    assert not KeptRecord.objects.exists()


def test_what_is_kept_names_nobody():
    user = _member(username="rin", email="rin@example.com", display_name="Rin")
    issue_strike(user, "stolen_art", by=UserFactory(username="boss"))
    expires_at = Strike.objects.get().expires_at
    _erase(user)
    record = KeptRecord.objects.values().get()
    assert set(record) == {
        "id", "account_hash", "strikes", "apex_banned_until", "was_locked", "keep_until"
    }  # fmt: skip
    assert [set(strike) for strike in record["strikes"]] == [{"reason", "created_at", "expires_at"}]
    assert (record["was_locked"], record["keep_until"]) == (False, expires_at)
    text = str(record).lower()
    assert not any(word in text for word in (UID, "rin@", "'rin", "boss"))


def test_the_hash_needs_the_secret(settings):
    user = _member(is_active=False)
    _erase(user)
    assert kept_records.is_locked_out("google", UID)
    settings.ACCOUNT_HASH_SECRET = "another"
    assert not kept_records.is_locked_out("google", UID)


def test_strikes_and_ban_apply_again(rf):
    user = _member()
    issue_strike(user, "stolen_art", by=None)
    issue_strike(user, "nsfw", by=None)
    user.refresh_from_db()
    before = list(Strike.objects.order_by("pk").values_list("reason", "created_at", "expires_at"))
    banned_until = user.apex_banned_until
    _erase(user)
    assert not Strike.objects.exists()

    back = _sign_up(rf)
    after = Strike.objects.filter(user=back).order_by("pk")
    assert list(after.values_list("reason", "created_at", "expires_at")) == before
    assert back.apex_banned_until == banned_until
    assert not KeptRecord.objects.exists()  # the account has it again
    # An admin can still undo it, ban included.
    revoke_strike(after.get(reason="stolen_art"), by=None)
    back.refresh_from_db()
    assert back.apex_banned_until is None


def test_what_ran_out_meanwhile_does_not_come_back(rf):
    user = _member()
    first, second = (issue_strike(user, "nsfw", by=None) for _ in range(2))
    soon = timezone.now() + timedelta(hours=1)
    Strike.objects.filter(pk=first.pk).update(expires_at=soon)
    _erase(user)
    record = KeptRecord.objects.get()
    record.strikes[0]["expires_at"] = timezone.now().isoformat()
    record.save()
    back = _sign_up(rf)
    assert [s.expires_at for s in Strike.objects.filter(user=back)] == [second.expires_at]


def test_somebody_else_is_not_struck(rf):
    user = _member()
    issue_strike(user, "stolen_art", by=None)
    _erase(user)
    other = _sign_up(rf, uid="999")
    assert other.apex_banned_until is None and not Strike.objects.exists()
    assert KeptRecord.objects.count() == 1


def test_a_locked_account_can_not_sign_up_again(rf):
    _erase(_member(is_active=False))
    record = KeptRecord.objects.get()
    assert record.was_locked
    assert timedelta(days=729) < record.keep_until - timezone.now() <= timedelta(days=730)
    assert _sign_up(rf) is None
    assert not SocialAccount.objects.exists()
    assert KeptRecord.objects.exists()

    KeptRecord.objects.update(keep_until=timezone.now())  # two years later
    assert _sign_up(rf) is not None


def test_a_young_age_is_not_a_ban():
    """Signing up asks for the date of birth again, and they may be old enough by then."""
    young = date.today() - timedelta(days=15 * 365)
    _erase(_member(is_active=False, date_of_birth=young))
    assert not KeptRecord.objects.exists()


def test_giving_up_halfway_through_signing_up_does_not_wipe_it(rf):
    user = _member()
    issue_strike(user, "stolen_art", by=None)
    _erase(user)
    back = _sign_up(rf)
    with pytest.raises(AccountRefused):
        complete_onboarding(
            back, username="back", avatar_url="/avatars/1.svg", accept_terms=True,
            date_of_birth=date.today() - timedelta(days=10 * 365),
        )  # fmt: skip
    assert not User.objects.filter(pk=back.pk).exists()
    assert Strike.objects.filter(user=_sign_up(rf)).count() == 1


def test_an_admin_deleting_the_account_keeps_it_too():
    user = _member()
    issue_strike(user, "nsfw", by=None)
    User.objects.filter(pk=user.pk).delete()
    assert KeptRecord.objects.count() == 1


def test_records_go_when_they_are_over():
    user = _member()
    issue_strike(user, "nsfw", by=None)
    _erase(user)
    assert purge_kept_records_task() == 0
    KeptRecord.objects.update(keep_until=timezone.now())
    assert purge_kept_records_task() == 1
    assert not KeptRecord.objects.exists()
