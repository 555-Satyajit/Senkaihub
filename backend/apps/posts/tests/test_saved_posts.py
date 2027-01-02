"""The list of saved posts: whose it is, what it leaves out, and its order."""

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.posts.models import Post, PostBookmark
from apps.posts.tests.factories import PostFactory
from apps.users.models import Block
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def reader():
    return UserFactory()


def _get(user, **params):
    client = Client()
    if user:
        client.force_login(user)
    return client.get("/api/posts/saved", params)


def _save(user, *posts):
    for post in posts:
        PostBookmark.objects.create(user=user, post=post)


def _titles(user) -> list[str]:
    return [item["title"] for item in _get(user).json()["items"]]


def test_only_ones_own_and_the_latest_saved_first(reader):
    written_first = PostFactory(title="written first")
    written_second = PostFactory(title="written second")
    _save(reader, written_second, written_first)
    _save(UserFactory(), PostFactory(title="somebody else's"))
    assert _titles(reader) == ["written first", "written second"]
    assert all(item["is_bookmarked"] for item in _get(reader).json()["items"])
    assert _get(None).status_code == 401


def test_what_the_reader_may_no_longer_see_is_left_out(reader):
    kept, held, private, blocked, deleted = (
        PostFactory(title=title, author=UserFactory())
        for title in ("kept", "held", "private", "blocked", "deleted")
    )
    _save(reader, kept, held, private, blocked, deleted)
    assert len(_titles(reader)) == 5
    Post.objects.filter(pk=held.pk).update(apex_status=Post.ApexStatus.HELD)
    private.author.is_private = True
    private.author.save()
    Block.objects.create(blocker=blocked.author, blocked=reader)
    deleted.delete()
    assert _titles(reader) == ["kept"]


def test_pages_and_queries(reader):
    posts = [PostFactory(title=str(n)) for n in range(13)]
    _save(reader, *posts[:2])
    _titles(reader)  # fills the caches
    with CaptureQueriesContext(connection) as few:
        assert len(_titles(reader)) == 2
    _save(reader, *posts[2:])
    with CaptureQueriesContext(connection) as many:
        first = _get(reader).json()
    assert len(many) == len(few)
    rest = _get(reader, cursor=first["next_cursor"]).json()
    shown = [item["title"] for item in first["items"] + rest["items"]]
    assert shown == [str(n) for n in reversed(range(13))]
    assert rest["next_cursor"] is None
    assert _get(reader, cursor="nonsense").status_code == 400
