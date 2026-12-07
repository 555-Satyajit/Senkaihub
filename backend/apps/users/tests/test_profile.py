import pytest
from django.contrib.auth import get_user_model
from django.test import Client

User = get_user_model()


@pytest.mark.django_db
def test_get_public_profile_succeeds_without_email():
    User.objects.create_user(
        username="gojo",
        email="gojo@example.com",
        display_name="Satoru Gojo",
        bio="The strongest.",
        avatar_url="/avatars/1.svg",
        is_private=False,
    )
    client = Client()
    res = client.get("/api/users/gojo/profile")
    assert res.status_code == 200
    data = res.json()
    assert data["username"] == "gojo"
    assert data["display_name"] == "Satoru Gojo"
    assert data["bio"] == "The strongest."
    assert data["is_private"] is False
    assert "email" not in data


@pytest.mark.django_db
def test_get_private_profile_blocks_other_users_but_allows_owner():
    owner = User.objects.create_user(username="itachi", email="i@example.com", is_private=True)
    other = User.objects.create_user(username="sasuke", email="s@example.com")

    anon_client = Client()
    assert anon_client.get("/api/users/itachi/profile").status_code == 403

    other_client = Client()
    other_client.force_login(other)
    assert other_client.get("/api/users/itachi/profile").status_code == 403

    owner_client = Client()
    owner_client.force_login(owner)
    assert owner_client.get("/api/users/itachi/profile").status_code == 200


@pytest.mark.django_db
def test_get_unknown_profile_returns_404():
    client = Client()
    assert client.get("/api/users/nobody_here/profile").status_code == 404


@pytest.mark.django_db
def test_patch_profile_requires_auth_and_updates_fields():
    user = User.objects.create_user(username="naruto", email="n@example.com")

    anon_client = Client()
    res = anon_client.patch(
        "/api/users/me/profile",
        data={"bio": "Hokage"},
        content_type="application/json",
    )
    assert res.status_code == 401

    auth_client = Client()
    auth_client.force_login(user)
    res = auth_client.patch(
        "/api/users/me/profile",
        data={"display_name": "Naruto Uzumaki", "bio": "Future Hokage", "is_private": True},
        content_type="application/json",
    )
    assert res.status_code == 200
    data = res.json()
    assert data["display_name"] == "Naruto Uzumaki"
    assert data["bio"] == "Future Hokage"
    assert data["is_private"] is True
