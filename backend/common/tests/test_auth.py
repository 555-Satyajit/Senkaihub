import re
import uuid

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.users.tests.factories import UserFactory
from common.auth import viewer_of
from config.api import api

POST_ID = uuid.uuid4()
UPLOAD_ID = uuid.uuid4()

# Every state-changing endpoint except logout and onboarding itself.
WRITE_ENDPOINTS = [
    ("post", "/api/posts/"),
    ("post", f"/api/posts/{POST_ID}/shard"),
    ("post", f"/api/posts/{POST_ID}/vote"),
    ("post", f"/api/posts/{POST_ID}/bookmark"),
    ("post", f"/api/posts/{POST_ID}/comments"),
    ("patch", "/api/posts/comments/1"),
    ("delete", "/api/posts/comments/1"),
    ("post", "/api/posts/comments/1/shard"),
    ("patch", f"/api/posts/{POST_ID}"),
    ("delete", f"/api/posts/{POST_ID}"),
    ("post", "/api/media/banner-uploads"),
    ("post", f"/api/media/banner-uploads/{UPLOAD_ID}/confirm"),
    ("post", "/api/media/proof-uploads"),
    ("post", f"/api/media/proof-uploads/{UPLOAD_ID}/confirm"),
    ("post", f"/api/posts/{POST_ID}/proof"),
    ("patch", "/api/users/me/profile"),
    ("post", "/api/users/someone/follow"),
    ("delete", "/api/users/someone/follow"),
]


def _call(client, method: str, path: str):
    return client.generic(method.upper(), path, data="{}", content_type="application/json")


@pytest.mark.django_db
@pytest.mark.parametrize(("method", "path"), WRITE_ENDPOINTS)
def test_write_endpoints_require_onboarding(client, method, path):
    client.force_login(UserFactory(onboarded_at=None))
    res = _call(client, method, path)
    assert res.status_code == 403
    assert res.json()["code"] == "onboarding_required"


@pytest.mark.django_db
@pytest.mark.parametrize(("method", "path"), WRITE_ENDPOINTS)
def test_write_endpoints_still_require_login(client, method, path):
    assert _call(client, method, path).status_code == 401


# For signing up or leaving. Everything else that needs an account needs a finished one.
OPEN_WHILE_SIGNING_UP = {
    ("get", "/api/users/me"),
    ("get", "/api/users/username-availability"),
    ("post", "/api/users/me/onboarding"),
    ("post", "/api/users/me/date-of-birth"),
    ("post", "/api/users/logout"),
    ("delete", "/api/users/me/deletion"),
}


def _endpoints_with_login() -> set[tuple[str, str]]:
    paths = api.get_openapi_schema()["paths"]
    return {(m, path) for path, ms in paths.items() for m, op in ms.items() if "security" in op}


@pytest.mark.django_db
def test_every_endpoint_with_login_requires_onboarding(client):
    """Reads included, and endpoints that don't exist yet."""
    endpoints = _endpoints_with_login()
    assert endpoints > OPEN_WHILE_SIGNING_UP
    client.force_login(UserFactory(date_of_birth=None))
    wrong = {}
    for method, path in sorted(endpoints - OPEN_WHILE_SIGNING_UP):
        res = _call(client, method, re.sub(r"\{.*?\}", "1", path))
        if res.status_code != 403 or res.json()["code"] != "onboarding_required":
            wrong[method, path] = res.status_code
    assert wrong == {}


@pytest.mark.django_db
def test_an_unfinished_account_sees_what_a_visitor_sees(rf):
    request = rf.get("/")
    for user, is_known in [
        (UserFactory(), True),
        (UserFactory(date_of_birth=None), False),
        (UserFactory(onboarded_at=None), False),
        (AnonymousUser(), False),
    ]:
        request.user = user
        assert viewer_of(request).is_authenticated is is_known


@pytest.mark.django_db
def test_user_who_needs_onboarding_can_onboard(client):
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
    assert client.post(f"/api/posts/{POST_ID}/bookmark").json()["code"] != "onboarding_required"


@pytest.mark.django_db
def test_user_who_needs_onboarding_can_log_out(client):
    client.force_login(UserFactory(onboarded_at=None))
    assert client.post("/api/users/logout").status_code == 204
