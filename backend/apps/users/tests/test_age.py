"""The date of birth at sign-up, and what happens to people who are too young."""

import json
from datetime import date

import pytest
from allauth.account.models import EmailAddress
from allauth.headless.socialaccount.internal import complete_login
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.contrib.sessions.models import Session
from django.test import Client, RequestFactory

from apps.users import age, services
from apps.users.models import User
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation
from config.api import api

pytestmark = pytest.mark.django_db
TODAY = date(2027, 1, 2)
SIXTEEN_TODAY, SIXTEEN_TOMORROW = "2011-01-02", "2011-01-03"


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setattr(age, "utc_today", lambda: TODAY)


def _client(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


def _post(client, path, body):
    return client.post(f"/api/users/me/{path}", body, content_type="application/json")


def _sign_up(client, date_of_birth, **fields):
    body = {"username": "Kuro_7", "avatar_url": "/avatars/3.svg", "accept_terms": True, **fields}
    return _post(client, "onboarding", {**body, "date_of_birth": date_of_birth})


def _newcomer():
    """As Google sign-in leaves them."""
    user = UserFactory(username="rin_tanaka", email="rin@example.com", onboarded_at=None)
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    SocialAccount.objects.create(
        user=user, provider="google", uid="google-77", extra_data={"name": "Rin Tanaka"}
    )
    return user


def _older_account(**fields):
    """Finished signing up before we asked."""
    return UserFactory(date_of_birth=None, **fields)


@pytest.mark.parametrize(
    ("born", "today", "years"),
    [
        (date(2011, 1, 2), date(2027, 1, 2), 16),
        (date(2011, 1, 3), date(2027, 1, 2), 15),
        (date(2008, 2, 29), date(2024, 2, 28), 15),
        (date(2008, 2, 29), date(2024, 2, 29), 16),
        # No 29 February that year.
        (date(2008, 2, 29), date(2026, 2, 28), 17),
        (date(2008, 2, 29), date(2026, 3, 1), 18),
    ],
)
def test_age_on(born, today, years):
    assert age.age_on(born, today) == years


def test_sixteen_today_can_join():
    client = _client(_newcomer())
    response = _sign_up(client, SIXTEEN_TODAY)
    assert response.status_code == 200
    assert response.json()["date_of_birth"] == SIXTEEN_TODAY
    assert response.json()["needs_onboarding"] is False
    assert client.get("/api/users/me").status_code == 200


def test_sixteen_tomorrow_is_erased_completely():
    user = _newcomer()
    client, other_browser, somebody_else = _client(user), _client(user), _client(UserFactory())
    session = other_browser.session
    session["account_authentication_methods"] = [{"provider": "google", "uid": "google-77"}]
    session.save()
    assert client.get("/api/users/rin_tanaka/profile").status_code == 200  # now it is cached

    response = _sign_up(client, SIXTEEN_TOMORROW)

    assert response.status_code == 403
    assert response.json()["code"] == "under_minimum_age"
    assert "at least 16" in response.json()["message"]
    assert not User.objects.filter(pk=user.pk).exists()
    assert not EmailAddress.objects.exists()
    assert not SocialAccount.objects.exists()
    assert "google-77" not in json.dumps([s.get_decoded() for s in Session.objects.all()])
    for browser in (client, other_browser):
        assert browser.get("/api/users/me").status_code == 401
    assert somebody_else.get("/api/users/me").status_code == 200


def test_erased_profile_isnt_served_from_the_cache(django_capture_on_commit_callbacks):
    client = _client(_newcomer())
    client.get("/api/users/rin_tanaka/profile")
    with django_capture_on_commit_callbacks(execute=True):
        _sign_up(client, SIXTEEN_TOMORROW)
    assert client.get("/api/users/rin_tanaka/profile").status_code == 404


@pytest.mark.parametrize(
    ("born", "status"),
    [("2027-01-03", 400), ("1900-01-01", 400), ("2011-02-30", 422), ("", 422), (None, 422)],
)
def test_impossible_dates_change_nothing(born, status):
    newcomer, older = _newcomer(), _older_account()
    responses = [
        _sign_up(_client(newcomer), born),
        _post(_client(older), "date-of-birth", {"date_of_birth": born}),
    ]
    for response in responses:
        assert response.status_code == status
        assert "date_of_birth" in response.json()["fields"]
    for user in (newcomer, older):
        user.refresh_from_db()
        assert user.date_of_birth is None
        assert user.is_active


def test_a_good_date_never_unlocks_an_account():
    user = _older_account()
    User.objects.filter(pk=user.pk).update(is_active=False)  # an admin, after the login was checked
    services.add_date_of_birth(user, date(2000, 1, 1))
    user.refresh_from_db()
    assert not user.is_active


def test_a_second_answer_after_the_account_was_erased_is_401():
    user = _newcomer()
    User.objects.filter(pk=user.pk).delete()  # by the first answer
    with pytest.raises(RuleViolation) as refused:
        services.complete_onboarding(
            user,
            username="ShadowRonin_42",
            avatar_url="/avatars/3.svg",
            accept_terms=True,
            date_of_birth=date(2000, 1, 1),
        )
    assert (refused.value.status, refused.value.code) == (401, "not_authenticated")


def test_the_limit_is_one_setting(settings):
    settings.MINIMUM_AGE = 18
    response = _sign_up(_client(_newcomer()), "2010-01-01")
    assert response.status_code == 403
    assert "at least 18" in response.json()["message"]


def test_older_accounts_are_asked_once():
    client = _client(_older_account())
    me = client.get("/api/users/me").json()
    assert (me["needs_onboarding"], me["needs_only_date_of_birth"]) == (True, True)
    assert client.post("/api/users/someone/follow").json()["code"] == "onboarding_required"

    me = _post(client, "date-of-birth", {"date_of_birth": SIXTEEN_TODAY}).json()
    assert (me["needs_onboarding"], me["needs_only_date_of_birth"]) == (False, False)
    assert client.post("/api/users/someone/follow").status_code == 404

    again = _post(client, "date-of-birth", {"date_of_birth": "2000-01-01"})
    assert (again.status_code, again.json()["code"]) == (409, "date_of_birth_already_set")
    assert client.get("/api/users/me").json()["date_of_birth"] == SIXTEEN_TODAY


def test_an_older_account_that_is_too_young_is_locked_but_kept():
    user = _older_account()
    client, other_browser = _client(user), _client(user)
    response = _post(client, "date-of-birth", {"date_of_birth": SIXTEEN_TOMORROW})
    assert (response.status_code, response.json()["code"]) == (403, "account_locked")
    user.refresh_from_db()
    assert not user.is_active
    assert user.email
    for browser in (client, other_browser):
        assert browser.get("/api/users/me").status_code == 401


def test_each_question_is_only_for_its_own_accounts():
    newcomer = _post(_client(_newcomer()), "date-of-birth", {"date_of_birth": SIXTEEN_TOMORROW})
    assert (newcomer.status_code, newcomer.json()["code"]) == (403, "onboarding_required")
    older = _older_account()
    response = _sign_up(_client(older), SIXTEEN_TOMORROW)
    assert (response.status_code, response.json()["code"]) == (409, "already_onboarded")
    assert User.objects.filter(pk=older.pk, is_active=True).exists()


def test_a_locked_account_is_told_so_when_it_signs_in(rf: RequestFactory):
    user = _newcomer()
    User.objects.filter(pk=user.pk).update(is_active=False)
    request = rf.get("/")
    request.session = Client().session
    login = SocialLogin(
        user=User(email=user.email), account=SocialAccount(provider="google", uid="google-77")
    )
    login.state = {"process": "login", "next": "https://senkai.test/login"}
    assert "error=account_locked" in complete_login(request, login)["Location"]


def test_the_date_is_only_in_the_owners_own_response(caplog):
    user = UserFactory(date_of_birth=date(1999, 12, 31))
    response = _client(UserFactory()).get(f"/api/users/{user.username}/profile")
    assert response.status_code == 200
    assert "1999-12-31" not in response.content.decode()
    schemas = api.get_openapi_schema()["components"]["schemas"]
    having = {name for name, schema in schemas.items() if "date_of_birth" in json.dumps(schema)}
    assert having == {"MeOut", "OnboardingIn", "DateOfBirthIn"}

    _sign_up(_client(_newcomer()), SIXTEEN_TOMORROW)
    _post(_client(_older_account()), "date-of-birth", {"date_of_birth": SIXTEEN_TOMORROW})
    assert SIXTEEN_TOMORROW not in caplog.text
