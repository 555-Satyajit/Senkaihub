"""Blocking somebody. What it hides, endpoint by endpoint, is in test_who_sees_what.py."""

import pytest
from django.core.cache import cache
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.clans.models import ClanMembership
from apps.clans.tests.factories import add_user, make_clan
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.posts.models import PostComment
from apps.posts.tests.factories import PostCategoryFactory, PostFactory
from apps.users.block_services import block_user
from apps.users.models import Block, Follow
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def me():
    return UserFactory(username="me_myself")


@pytest.fixture
def other():
    return UserFactory(username="other_one", display_name="Other")


def _client(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


def _bell(user) -> list[dict]:
    return _client(user).get("/api/notifications/").json()["items"]


def test_blocking_ends_both_follows_and_unblocking_does_not_bring_them_back(me, other):
    Follow.objects.create(follower=me, following=other)
    Follow.objects.create(follower=other, following=me)
    client = _client(me)
    for _ in range(2):  # twice is fine
        assert client.post("/api/users/OTHER_one/block").status_code == 204
    assert Block.objects.count() == 1
    assert client.get("/api/users/me/blocks").json() == [
        {"username": "other_one", "display_name": "Other", "avatar_url": ""}
    ]
    for _ in range(2):
        assert client.delete("/api/users/other_one/block").status_code == 204
    assert not Follow.objects.exists()
    assert client.get("/api/users/other_one/profile").status_code == 200
    assert client.post("/api/users/other_one/follow").status_code == 204


def test_nobody_learns_that_they_were_blocked(me, other):
    block_user(other, me.username)
    client = _client(me)
    assert client.get("/api/users/me/blocks").json() == []
    for method, path in [
        ("get", "profile"),
        ("post", "follow"),
        ("delete", "follow"),
        ("post", "block"),
        ("delete", "block"),
    ]:
        answers = [
            getattr(client, method)(f"/api/users/{name}/{path}") for name in ("other_one", "nobody")
        ]
        assert answers[0].status_code == answers[1].status_code == 404
        assert answers[0].json() == answers[1].json()
    assert not Notification.objects.exists()


def test_blocking_each_other_and_then_undoing_one(me, other):
    block_user(me, other.username)
    Block.objects.create(blocker=other, blocked=me)
    client = _client(me)
    assert client.get("/api/users/other_one/profile").json()["code"] == "blocked_by_you"
    assert client.delete("/api/users/other_one/block").status_code == 204
    assert client.get("/api/users/other_one/profile").status_code == 404


def test_cannot_block_oneself_or_nobody(me):
    client = _client(me)
    assert client.post("/api/users/me_myself/block").status_code == 400
    assert client.post("/api/users/nobody/block").status_code == 404


@pytest.mark.parametrize("blocker_is_me", [True, False])
def test_notifications_stop_and_the_old_ones_go(
    me, other, blocker_is_me, django_capture_on_commit_callbacks
):
    third = PostFactory(author=UserFactory())
    with django_capture_on_commit_callbacks(execute=True):
        notify([me.pk], Notification.Kind.FOLLOW, actor=other)
    assert len(_bell(me)) == 1
    block_user(*((me, other.username) if blocker_is_me else (other, me.username)))
    assert _bell(me) == []
    with django_capture_on_commit_callbacks(execute=True):
        notify([me.pk, third.author_id], Notification.Kind.COMMENT, actor=other, post=third)
    assert set(Notification.objects.filter(kind="comment").values_list("recipient", flat=True)) == {
        third.author_id
    }


def test_news_about_ones_own_clan_arrives_without_the_name(
    me, other, django_capture_on_commit_callbacks
):
    clan = make_clan(leader=other)
    block_user(me, other.username)
    with django_capture_on_commit_callbacks(execute=True):
        notify([me.pk], Notification.Kind.CLAN_KICKED, actor=other, clan=clan)
    [row] = _bell(me)
    assert (row["kind"], row["actor"], row["clan"]["name"]) == ("clan_kicked", None, clan.name)


def test_a_blocked_person_cannot_be_invited_and_nobody_leaves_a_clan(me):
    clan = make_clan(leader=me, slug="alpha")
    member, stranger = add_user(clan), UserFactory(username="stranger")
    for person in (member, stranger):
        block_user(person, me.username)
    answers = [
        _client(me).post(
            "/api/clans/alpha/invites",
            {"username": name},
            content_type="application/json",
        )
        for name in ("stranger", "nobody_here")
    ]
    assert answers[0].status_code == answers[1].status_code == 404
    assert answers[0].json() == answers[1].json()
    assert ClanMembership.objects.filter(clan=clan).count() == 2
    members = _client(member).get("/api/clans/alpha/members").json()
    assert me.username in str(members)


def test_pages_of_comments_stay_full_and_reach_the_end(me, other):
    post = PostFactory()
    for n in range(25):
        PostComment.objects.create(post=post, author=other, content=f"hidden {n}")
        if n % 5 == 0:
            PostComment.objects.create(post=post, author=post.author, content=f"shown {n}")
    url = f"/api/posts/{post.public_id}/comments"
    _client(post.author).get(url, {"limit": 2})  # fills the shared cache
    block_user(me, other.username)
    client, seen, cursor = _client(me), [], None
    while True:
        page = client.get(url, {"limit": 2, **({"cursor": cursor} if cursor else {})}).json()
        seen.append([comment["content"] for comment in page["items"]])
        if (cursor := page["next_cursor"]) is None:
            break
    assert seen == [["shown 0", "shown 5"], ["shown 10", "shown 15"], ["shown 20"]]


def test_a_reply_by_a_blocked_person_is_not_counted(me, other):
    post = PostFactory()
    comment = PostComment.objects.create(post=post, author=post.author, content="a", reply_count=2)
    for author in (other, post.author):
        PostComment.objects.create(post=post, author=author, content="b", reply_to=comment)
    block_user(me, other.username)
    page = _client(me).get(f"/api/posts/{post.public_id}/comments").json()
    assert page["items"][0]["reply_count"] == 1


def test_the_gallery_skips_a_page_that_is_all_by_a_blocked_person(me):
    category = PostCategoryFactory(is_gallery_eligible=True)
    old = {"shards_earned": 50, "date_joined": "2020-01-01T00:00:00Z"}
    art = {"category": category, "include_in_gallery": True, "image_url": "https://m.test/a.webp"}
    loud, quiet = UserFactory(**old), UserFactory(**old)
    for n in range(4):
        PostFactory(author=loud, apex_shards_count=90 - n, **art)
    PostFactory(author=quiet, title="Quiet art", apex_shards_count=1, **art)
    url, params = "/api/posts/apex/gallery", {"limit": 2, "lane": "top"}
    Client().get(url, params)
    block_user(me, loud.username)
    for _ in range(2):  # from the cache, then without
        page = _client(me).get(url, params).json()
        assert [item["title"] for item in page["items"]] == ["Quiet art"]
        assert page["next_cursor"] is None
        cache.clear()


@pytest.mark.parametrize("path", ["/api/posts/", "/api/posts/apex/gallery"])
def test_queries_do_not_grow_with_the_page_or_the_blocks(me, path, django_assert_num_queries):
    category = PostCategoryFactory(is_gallery_eligible=True)
    old = {"shards_earned": 50, "date_joined": "2020-01-01T00:00:00Z"}

    def add(count):
        for _ in range(count):
            art = {"include_in_gallery": True, "image_url": "https://m.test/a.webp"}
            PostFactory(author=UserFactory(**old), category=category, **art)
            block_user(me, UserFactory().username)
        cache.clear()

    client = _client(me)
    add(1)
    with CaptureQueriesContext(
        connection,
    ) as queries:
        assert len(client.get(path).json()["items"]) == 1
    add(8)
    with django_assert_num_queries(len(queries)):
        assert len(client.get(path).json()["items"]) == 9
    assert len(queries) <= 9
