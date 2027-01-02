"""Real simultaneous requests. SQLite ignores select_for_update, so these need Postgres."""

import pytest
from django.db import connection
from django.test import Client

from apps.clans.models import ClanRole
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.clans.tests.test_concurrency import _together
from apps.exports.tasks import build_export_task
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


def test_two_downloads_at_once_make_one(settings, monkeypatch):
    settings.R2_PRIVATE_BUCKET = "private-test"
    monkeypatch.setattr(build_export_task, "delay", lambda export_id: None)
    for _ in range(6):
        user = UserFactory()
        clients = _client(user), _client(user)
        answers = _together(*[lambda c=c: c.post("/api/exports/") for c in clients])
        assert answers == ["201", "export_in_progress"]
        assert user.data_exports.count() == 1


def test_nobody_is_handed_a_clan_while_deleting_their_account():
    url = "/api/users/me/deletion"
    for _ in range(6):
        clan = make_clan()
        leader, heir = leader_of(clan), add_user(clan)
        leader_client, heir_client = _client(leader), _client(heir)
        asked = {"confirm_username": heir.username}
        answers = _together(
            lambda c=leader_client, k=clan, h=heir: c.post(
                f"/api/clans/{k.slug}/transfer",
                {"username": h.username},
                content_type="application/json",
            ),
            lambda c=heir_client, a=asked: c.post(url, a, content_type="application/json"),
        )
        heir.refresh_from_db()
        is_leader = clan.memberships.get(user=heir).role == ClanRole.LEADER
        assert is_leader == (heir.deletion_requested_at is None), answers
