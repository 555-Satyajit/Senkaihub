"""Private accounts: asking to follow one, and who the owner lets in."""

import pytest
from django.test import Client

from apps.notifications.models import Notification
from apps.users.models import Follow, FollowRequest
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _client(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def owner():
    return UserFactory(username="private_one", is_private=True, bio="only for followers")


@pytest.fixture
def fan():
    return UserFactory(username="fan")


def _follow(fan):
    return _client(fan).post("/api/users/private_one/follow").status_code


def _names(client, path) -> list[str]:
    return [person["username"] for person in client.get(f"/api/users/me/{path}").json()["items"]]


def test_following_a_private_account_asks_first(owner, fan, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        assert _follow(fan) == 204
        assert _follow(fan) == 204
    assert FollowRequest.objects.count() == 1
    assert not Follow.objects.exists()
    [notification] = Notification.objects.all()
    assert (notification.recipient, notification.kind) == (owner, "follow_request")
    assert _names(_client(owner), "follow-requests") == ["fan"]


def test_the_card_has_only_what_it_takes_to_ask(owner, fan):
    card = {
        "username": "private_one",
        "display_name": owner.display_name,
        "avatar_url": owner.avatar_url,
        "is_private": True,
        "is_requested": False,
    }
    assert Client().get("/api/users/private_one/card").json() == card
    _follow(fan)
    assert _client(fan).get("/api/users/private_one/card").json() == {**card, "is_requested": True}
    assert _client(UserFactory()).get("/api/users/private_one/card").json() == card


def test_accepting_lets_them_in(owner, fan):
    _follow(fan)
    client = _client(owner)
    assert client.post("/api/users/me/follow-requests/fan/accept").status_code == 204
    assert _names(client, "follow-requests") == []
    assert _names(client, "followers") == ["fan"]
    profile = _client(fan).get("/api/users/private_one/profile").json()
    assert (profile["bio"], profile["is_following"]) == ("only for followers", True)
    # Once more, from another tab.
    answer = client.post("/api/users/me/follow-requests/fan/accept")
    assert (answer.status_code, answer.json()["code"]) == (404, "follow_request_not_found")


def test_declining_and_withdrawing(owner, fan):
    client = _client(owner)
    _follow(fan)
    assert client.delete("/api/users/me/follow-requests/fan").status_code == 204
    assert not FollowRequest.objects.exists()
    _follow(fan)
    assert _client(fan).delete("/api/users/private_one/follow").status_code == 204
    assert client.post("/api/users/me/follow-requests/fan/accept").status_code == 404
    assert not Follow.objects.exists()


def test_nobody_answers_somebody_elses_request(owner, fan):
    _follow(fan)
    for user in (fan, UserFactory()):
        client = _client(user)
        assert _names(client, "follow-requests") == []
        assert client.post("/api/users/me/follow-requests/fan/accept").status_code == 404
    assert not Follow.objects.exists()


def test_removing_a_follower_shuts_them_out(owner, fan):
    Follow.objects.create(follower=fan, following=owner)
    assert _client(owner).delete("/api/users/me/followers/fan").status_code == 204
    assert _client(fan).get("/api/users/private_one/profile").status_code == 403


def test_going_public_accepts_who_waits_and_going_private_keeps_them(owner, fan):
    _follow(fan)
    client = _client(owner)

    def switch(is_private):
        return client.patch(
            "/api/users/me/profile", {"is_private": is_private}, content_type="application/json"
        ).json()["followers_count"]

    assert switch(False) == 1
    assert not FollowRequest.objects.exists()
    assert switch(True) == 1
    assert _client(fan).get("/api/users/private_one/profile").status_code == 200


@pytest.mark.parametrize("blocker", ["owner", "fan"])
def test_a_block_ends_the_request_and_refuses_another(owner, fan, blocker):
    _follow(fan)
    one, other = (owner, fan) if blocker == "owner" else (fan, owner)
    _client(one).post(f"/api/users/{other.username}/block")
    assert not FollowRequest.objects.exists()
    assert _follow(fan) == 404
    assert not FollowRequest.objects.exists()


def test_lists_are_paged(owner):
    client = _client(owner)
    people = [UserFactory() for _ in range(23)]
    Follow.objects.bulk_create([Follow(follower=p, following=owner) for p in people])
    FollowRequest.objects.bulk_create([FollowRequest(sender=p, target=owner) for p in people])
    for path in ("followers", "follow-requests"):
        first = client.get(f"/api/users/me/{path}").json()
        rest = client.get(f"/api/users/me/{path}", {"cursor": first["next_cursor"]}).json()
        assert (len(first["items"]), len(rest["items"])) == (20, 3)
        assert rest["next_cursor"] is None
        found = {person["username"] for person in first["items"] + rest["items"]}
        assert found == {person.username for person in people}
