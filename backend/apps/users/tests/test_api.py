import pytest
from django.test import Client

from apps.users.tests.factories import UserFactory


@pytest.mark.django_db
def test_me_returns_current_user(client):
    user = UserFactory(onboarded_at=None)
    client.force_login(user)
    res = client.get("/api/users/me")
    assert res.status_code == 200
    assert res.json()["username"] == user.username
    assert res.json()["needs_onboarding"] is True


@pytest.mark.django_db
def test_me_requires_login(client):
    assert client.get("/api/users/me").status_code == 401


@pytest.mark.django_db
def test_onboarding_completes_profile(client):
    client.force_login(UserFactory(onboarded_at=None))
    res = client.post(
        "/api/users/me/onboarding",
        {
            "username": "ShadowRonin_42",
            "avatar_url": "/avatars/3.svg",
            "accept_terms": True,
            "date_of_birth": "2000-01-01",
        },
        content_type="application/json",
    )
    assert res.status_code == 200
    assert res.json()["needs_onboarding"] is False
    assert res.json()["username"] == "ShadowRonin_42"


@pytest.mark.django_db
def test_onboarding_rejects_taken_username(client):
    UserFactory(username="KuroSage")
    client.force_login(UserFactory(onboarded_at=None))
    res = client.post(
        "/api/users/me/onboarding",
        {
            "username": "kurosage",
            "avatar_url": "/avatars/3.svg",
            "accept_terms": True,
            "date_of_birth": "2000-01-01",
        },
        content_type="application/json",
    )
    assert res.status_code == 409
    assert res.json()["code"] == "username_taken"


@pytest.mark.django_db
def test_onboarding_enforces_csrf():
    csrf_client = Client(enforce_csrf_checks=True)
    csrf_client.force_login(UserFactory(onboarded_at=None))
    res = csrf_client.post(
        "/api/users/me/onboarding",
        {
            "username": "ShadowRonin_42",
            "avatar_url": "/avatars/3.svg",
            "accept_terms": True,
            "date_of_birth": "2000-01-01",
        },
        content_type="application/json",
    )
    assert res.status_code == 403


@pytest.mark.django_db
def test_username_availability(client):
    UserFactory(username="KuroSage")
    client.force_login(UserFactory(onboarded_at=None))
    assert client.get("/api/users/username-availability?username=kurosage").json() == {
        "available": False,
        "reason": "taken",
    }
    assert client.get("/api/users/username-availability?username=NovaBlade_9").json() == {
        "available": True,
        "reason": None,
    }


@pytest.mark.django_db
def test_csrf_sets_cookie(client):
    res = client.get("/api/users/csrf")
    assert res.status_code == 204
    assert "csrftoken" in res.cookies


@pytest.mark.django_db
def test_logout_ends_session(client):
    client.force_login(UserFactory())
    assert client.post("/api/users/logout").status_code == 204
    assert client.get("/api/users/me").status_code == 401
