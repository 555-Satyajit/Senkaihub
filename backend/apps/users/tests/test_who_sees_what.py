"""One table: who can read whose profile, posts and comments, through every endpoint.

Every shared cache is warmed first, by a visitor and by somebody who sees everything.
"""

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.clans.tests.factories import ClanVaultFactory, add_user, make_clan
from apps.posts.apex_services import build_hof_snapshot
from apps.posts.models import HallOfFameEntry, Post, PostBookmark, PostCategory, PostComment
from apps.users.models import Block, Follow, FollowRequest, User
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

NAME = "the_owner"
TEXT = "written by the owner"
WEEK = "2026-W20"


@pytest.fixture
def world():
    """The owner's post, clan post, vault post and win, and a comment of theirs on a post of
    somebody else, who quotes it."""
    category = PostCategory.objects.create(name="Art", slug="art", is_gallery_eligible=True)
    old = timezone.now() - timedelta(days=60)
    clan = make_clan(slug="alpha")
    owner = add_user(clan, username=NAME, date_joined=old, shards_earned=50)
    host = UserFactory(username="host", date_joined=old, shards_earned=50)
    art = {"category": category, "image_url": "https://media.test/a.webp"}
    post = Post.objects.create(
        author=owner, title="Owner art", include_in_gallery=True, apex_shards_count=9, **art
    )
    hosted = Post.objects.create(author=host, title="Host art", **art)
    clan_post = Post.objects.create(
        author=owner, title="Owner clan", clan=clan, audience="clan", category=category
    )
    vault = ClanVaultFactory(clan=clan)
    Post.objects.create(
        author=owner,
        title="Owner vault",
        clan=clan,
        audience="clan",
        category=category,
        vault=vault,
        unlock_unit=1,
    )
    comment = PostComment.objects.create(post=hosted, author=owner, content=TEXT, reply_count=1)
    quoting = PostComment.objects.create(
        post=hosted, author=host, content="so true", reply_to=comment
    )
    Post.objects.filter(pk=hosted.pk).update(comments_count=2)
    HallOfFameEntry.objects.create(
        period_type="weekly",
        period_key=WEEK,
        scope="all",
        rank=1,
        post=post,
        author=owner,
        score=1,
        shards=1,
        comments=1,
        snapshot=build_hof_snapshot(post),
    )
    return {
        "owner": owner,
        "clan": clan,
        "post": post,
        "hosted": hosted,
        "clan_post": clan_post,
        "vault": vault,
        "comment": comment,
        "quoting": quoting,
    }


def _viewer(role: str, world):
    owner, clan = world["owner"], world["clan"]
    if role == "signed out":
        return None
    if role == "owner":
        return owner
    viewer = add_user(clan)  # in the same clan, so that only the role decides
    PostBookmark.objects.create(user=viewer, post=world["post"])
    if role == "follower":
        Follow.objects.create(follower=viewer, following=owner)
    if role == "requester":
        FollowRequest.objects.create(sender=viewer, target=owner)
    if role == "blocker":
        Block.objects.create(blocker=viewer, blocked=owner)
    if role == "blocked":
        Block.objects.create(blocker=owner, blocked=viewer)
    return viewer


def _client(user) -> Client:
    client = Client()
    if user is not None:
        client.force_login(User.objects.get(pk=user.pk))  # as signing in does
    return client


def _read(client: Client, world) -> dict:
    """What each endpoint gives away of the owner."""

    def get(path, **params):
        return client.get(f"/api/{path}", params)

    def titles(response):
        assert response.status_code == 200, response.content
        body = response.json()
        return [item["title"] for item in body["items"]]

    hosted = f"posts/{world['hosted'].public_id}"
    detail = get(hosted).json()
    comments = get(f"{hosted}/comments").json()["items"]
    [win] = get("posts/apex/hall-of-fame", period_key=WEEK).json()["entries"]
    host_in_feed = next(
        item for item in get("posts/").json()["items"] if item["title"] == "Host art"
    )
    return {
        "profile": get(f"users/{NAME}/profile").status_code,
        "card": get(f"users/{NAME}/card").status_code,
        "post": get(f"posts/{world['post'].public_id}").status_code,
        "comments of the post": get(f"posts/{world['post'].public_id}/comments").status_code,
        "feed": "Owner art" in titles(get("posts/")),
        "feed of the owner": "Owner art" in titles(get("posts/", author_username=NAME)),
        "gallery": "Owner art" in titles(get("posts/apex/gallery")),
        "win": win["post"] is not None and win["snapshot"]["author_username"] == NAME,
        "comment": TEXT in [comment["content"] for comment in comments],
        "comment in the detail": TEXT in [comment["content"] for comment in detail["comments"]],
        "quote": any(c["reply_to"] and c["reply_to"]["content"] == TEXT for c in comments),
        "comment count": (detail["comments_count"], host_in_feed["comments_count"]),
        "name anywhere": any(
            NAME in response.content.decode()
            for response in (
                get("posts/"),
                get("posts/apex/gallery"),
                get("posts/apex/hall-of-fame", period_key=WEEK),
                get(hosted),
                get(f"{hosted}/comments"),
            )
        ),
    }


SEES_ALL = {
    "profile": 200,
    "card": 200,
    "post": 200,
    "comments of the post": 200,
    "feed": True,
    "feed of the owner": True,
    "gallery": True,
    "win": True,
    "comment": True,
    "comment in the detail": True,
    "quote": True,
    "comment count": (2, 2),
    "name anywhere": True,
}
SEES_NOTHING = {
    "profile": 404,
    "card": 404,
    "post": 404,
    "comments of the post": 404,
    "feed": False,
    "feed of the owner": False,
    "gallery": False,
    "win": False,
    "comment": False,
    "comment in the detail": False,
    "quote": False,
    "comment count": (1, 1),
    "name anywhere": False,
}


PUBLIC_ACCOUNT = {
    "signed out": SEES_ALL,
    "stranger": SEES_ALL,
    "follower": SEES_ALL,
    "owner": SEES_ALL,
    "blocker": {**SEES_NOTHING, "profile": 403},  # "You blocked this account"
    "blocked": SEES_NOTHING,
}


# A private account still takes part: its comments on other people's posts stay, and so does its
# name in the Hall of Fame. Its profile and posts are for its followers, and by the Apex rules
# the gallery and the winners' posts leave it out for everybody.
NOT_ACCEPTED = {
    **SEES_ALL,
    "profile": 403,
    "post": 404,
    "comments of the post": 404,
    "feed": False,
    "feed of the owner": False,
    "gallery": False,
    "win": False,
}
ACCEPTED = {**SEES_ALL, "gallery": False, "win": False}
PRIVATE_ACCOUNT = {
    "signed out": NOT_ACCEPTED,
    "stranger": NOT_ACCEPTED,
    "requester": NOT_ACCEPTED,
    "follower": ACCEPTED,
    "owner": ACCEPTED,
    "blocker": {**SEES_NOTHING, "profile": 403},
    "blocked": SEES_NOTHING,
}


@pytest.mark.parametrize("role", PRIVATE_ACCOUNT)
def test_private_account(world, role):
    viewer = _viewer(role, world)
    # Warmed while the account was public, which it is no longer.
    _read(_client(None), world)
    owner = _client(world["owner"])
    owner.patch("/api/users/me/profile", {"is_private": True}, content_type="application/json")
    _read(owner, world)
    assert _read(_client(viewer), world) == PRIVATE_ACCOUNT[role]
    assert _read(_client(None), world) == NOT_ACCEPTED


@pytest.mark.parametrize("role", PRIVATE_ACCOUNT)
def test_account_that_waits_to_be_erased(world, role):
    """Hidden from everybody, also from who blocked it and from who saved the post. Its owner is
    signed out, and signing in again shows them no more than a visitor sees."""
    viewer = _viewer(role, world)
    _read(_client(None), world)
    owner = _client(world["owner"])
    _read(owner, world)
    asked = {"confirm_username": NAME}
    url = "/api/users/me/deletion"
    assert owner.post(url, asked, content_type="application/json").status_code == 204
    assert _read(owner, world) == SEES_NOTHING
    client = _client(viewer)
    assert _read(client, world) == SEES_NOTHING
    if viewer is not None and role != "owner":
        assert client.get("/api/posts/saved").json()["items"] == []
        assert client.get("/api/posts/", {"clan": "alpha"}).json()["items"] == []

    back = _client(world["owner"])
    assert back.delete(url).status_code == 200
    assert _read(back, world) == SEES_ALL
    assert _read(_client(None), world) == SEES_ALL


@pytest.mark.parametrize("role", PUBLIC_ACCOUNT)
def test_public_account(world, role):
    viewer = _viewer(role, world)
    _read(_client(None), world)
    _read(_client(world["owner"]), world)
    client = _client(viewer)
    assert _read(client, world) == PUBLIC_ACCOUNT[role]
    # And nothing of this viewer was left in a shared cache.
    assert _read(_client(None), world) == SEES_ALL


@pytest.mark.parametrize(("role", "sees"), [("stranger", True), ("blocker", False),
                                            ("blocked", False)])  # fmt: skip
def test_clan_posts(world, role, sees):
    client = _client(_viewer(role, world))
    vaults = client.get("/api/clans/alpha/vaults").json()
    feed = client.get("/api/posts/", {"clan": "alpha"}).json()["items"]
    assert [item["title"] for item in feed] == (["Owner clan"] if sees else [])
    # Not "one locked post" either: that would say there is something they can't see.
    assert [(v["unlocked_count"], v["locked_count"]) for v in vaults] == [(0, int(sees))]
    page = client.get(f"/api/clans/alpha/vaults/{world['vault'].pk}/posts").json()
    assert (page["items"], len(page["locked"])) == ([], int(sees))
    vault_post = Post.objects.get(title="Owner vault")
    answer = client.get(f"/api/posts/{vault_post.public_id}")
    assert answer.status_code == (403 if sees else 404)
    assert client.get(f"/api/posts/{world['clan_post'].public_id}").status_code == (
        200 if sees else 404
    )


@pytest.mark.parametrize("role", ["stranger", "follower", "requester", "blocker", "blocked"])
def test_saved_posts(world, role):
    client = _client(_viewer(role, world))

    def saved():
        return [item["title"] for item in client.get("/api/posts/saved").json()["items"]]

    assert saved() == ([] if role in ("blocker", "blocked") else ["Owner art"])
    User.objects.filter(pk=world["owner"].pk).update(is_private=True)
    assert saved() == (["Owner art"] if role == "follower" else [])


@pytest.mark.parametrize("role", ["blocker", "blocked"])
def test_writing_is_refused_as_if_the_other_did_not_exist(world, role):
    viewer = _viewer(role, world)
    client = _client(viewer)
    post, comment = world["post"].public_id, world["comment"].pk

    def send(path, data=None):
        response = client.post(f"/api/{path}", data or {}, content_type="application/json")
        return response.status_code, response.json()

    unknown_post = "00000000-0000-4000-8000-000000000000"
    for action, data in [
        ("comments", {"content": "hi"}),
        ("shard", None),
        ("bookmark", None),
        ("vote", {"option_id": 1}),
    ]:
        assert send(f"posts/{post}/{action}", data) == send(f"posts/{unknown_post}/{action}", data)
    hosted = f"posts/{world['hosted'].public_id}/comments"
    assert send(hosted, {"content": "hi", "reply_to_id": comment}) == send(
        hosted, {"content": "hi", "reply_to_id": 999999}
    )
    assert send(f"posts/comments/{comment}/shard") == send("posts/comments/999999/shard")
    assert send(f"users/{NAME}/follow") == send("users/nobody_here/follow")
    assert send("moderation/reports", {"post_id": str(post), "reason": "spam"}) == send(
        "moderation/reports", {"post_id": unknown_post, "reason": "spam"}
    )
    assert not Follow.objects.exists()
