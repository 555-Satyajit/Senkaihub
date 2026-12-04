import pytest


@pytest.mark.django_db
def test_headless_config_offers_google_only(client):
    res = client.get("/_allauth/browser/v1/config")
    assert res.status_code == 200
    providers = [p["id"] for p in res.json()["data"]["socialaccount"]["providers"]]
    assert providers == ["google"]
    assert "csrftoken" in res.cookies


@pytest.mark.django_db
def test_local_signup_is_closed(client):
    res = client.post(
        "/_allauth/browser/v1/auth/signup",
        {"email": "new@example.com", "password": "a-long-pass-phrase"},
        content_type="application/json",
    )
    assert res.status_code == 403
