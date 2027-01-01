from datetime import timedelta
from unittest import mock

import pytest
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from apps.users import activity
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()


@pytest.fixture
def user():
    return UserFactory()


@pytest.fixture
def client(user):
    client = Client()
    client.force_login(user)
    return client


def _seen(user):
    user.refresh_from_db()
    return user.last_active_at


def test_me_notes_it_at_most_once_an_hour(client, user):
    client.get("/api/users/me")
    first = _seen(user)
    assert timezone.now() - first < timedelta(minutes=1)
    client.get("/api/users/me")
    assert _seen(user) == first


def test_writes_note_it_too(client, user):
    client.post(f"/api/users/{UserFactory().username}/follow")
    assert _seen(user) is not None


def test_signed_out_requests_are_fine():
    assert Client().get("/api/users/me").status_code == 401


def test_skipped_while_the_cache_is_down(client, user):
    with mock.patch.object(activity.cache, "add", side_effect=ConnectionError):
        assert client.get("/api/users/me").status_code == 200
    assert _seen(user) is None
