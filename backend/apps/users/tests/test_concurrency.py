"""Real simultaneous requests. SQLite ignores select_for_update, so these need Postgres."""

import pytest
from django.db import connection
from django.test import Client

from apps.clans.tests.test_concurrency import _together
from apps.users.models import Block, Follow, FollowRequest
from apps.users.tests.factories import UserFactory

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(connection.vendor != "postgresql", reason="needs Postgres' row locks"),
]


def _client(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


def test_a_follow_never_slips_in_beside_a_block():
    for _ in range(6):
        fan, star = UserFactory(), UserFactory()
        fan_client, star_client = _client(fan), _client(star)
        _together(
            lambda c=fan_client, s=star: c.post(f"/api/users/{s.username}/follow"),
            lambda c=star_client, f=fan: c.post(f"/api/users/{f.username}/block"),
        )
        assert Block.objects.filter(blocker=star, blocked=fan).exists()
        assert not Follow.objects.filter(follower=fan, following=star).exists()


def test_blocking_each_other_at_once_does_not_deadlock():
    for _ in range(6):
        one, two = UserFactory(), UserFactory()
        clients = _client(one), _client(two)
        answers = _together(
            lambda c=clients[0], u=two: c.post(f"/api/users/{u.username}/block"),
            lambda c=clients[1], u=one: c.post(f"/api/users/{u.username}/block"),
        )
        assert answers == ["204", "not_found"]  # for the second, the first is gone already


def test_two_requests_at_once_create_one():
    for _ in range(6):
        fan, star = UserFactory(), UserFactory(is_private=True)
        clients = _client(fan), _client(fan)
        path = f"/api/users/{star.username}/follow"
        answers = _together(*[lambda c=c, p=path: c.post(p) for c in clients])
        assert answers == ["204", "204"]
        assert FollowRequest.objects.filter(sender=fan, target=star).count() == 1


def test_nobody_is_left_waiting_for_an_account_that_goes_public():
    for _ in range(6):
        fan, star = UserFactory(), UserFactory(is_private=True)
        fan_client, star_client = _client(fan), _client(star)
        _together(
            lambda c=fan_client, s=star: c.post(f"/api/users/{s.username}/follow"),
            lambda c=star_client: c.patch(
                "/api/users/me/profile", {"is_private": False}, content_type="application/json"
            ),
        )
        assert not FollowRequest.objects.exists()
        assert Follow.objects.filter(follower=fan, following=star).exists()


def test_a_request_never_survives_a_block_at_the_same_moment():
    for _ in range(6):
        fan, star = UserFactory(), UserFactory(is_private=True)
        fan_client, star_client = _client(fan), _client(star)
        _together(
            lambda c=fan_client, s=star: c.post(f"/api/users/{s.username}/follow"),
            lambda c=star_client, f=fan: c.post(f"/api/users/{f.username}/block"),
        )
        assert not FollowRequest.objects.exists()
