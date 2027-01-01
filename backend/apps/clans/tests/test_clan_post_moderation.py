"""Pinning a clan's posts and taking them out of the clan."""

from uuid import uuid4

import pytest

from apps.clans.models import Clan, ClanEvent
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, make_clan
from apps.posts.models import Post, PostCategory
from apps.posts.selectors import _visibility_q

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


@pytest.fixture
def category():
    return PostCategory.objects.create(name="Fan Art", slug="fan-art")


@pytest.fixture
def author(clan):
    return add_user(clan, username="author")


@pytest.fixture
def officer(clan):
    return add_user(clan, "officer")


@pytest.fixture
def new_post(clan, category, author):
    def make(**fields) -> Post:
        return Post.objects.create(
            **{"author": author, "category": category, "clan": clan, "title": "Art", **fields}
        )

    return make


def _path(post, *rest) -> str:
    return "/".join(["alpha/posts", str(getattr(post, "public_id", post)), *rest])


def _pinned(api, slug="alpha") -> list[str]:
    response = api.get(f"{slug}/pinned")
    assert response.status_code == 200
    return [item["title"] for item in response.json()]


def _sees(user, post) -> bool:
    return Post.objects.filter(_visibility_q(user), pk=post.pk).exists()


def test_pins_are_listed_newest_first_and_repeatable(new_post, officer):
    api = Api(officer)
    first, second = new_post(title="First"), new_post(title="Second", audience="clan")
    for post in (first, second, first):
        assert api.put(_path(post, "pin")).status_code == 204
    assert _pinned(api) == ["Second", "First"]
    assert _pinned(Api()) == ["First"]  # the other one is for members only

    for _ in range(2):
        assert api.delete(_path(second, "pin")).status_code == 204
    assert _pinned(api) == ["First"]
    events = ClanEvent.objects.order_by("id")
    assert [event.kind for event in events] == ["post_pinned", "post_pinned", "post_unpinned"]
    assert events[0].actor == officer
    assert events[0].target == first.author
    assert events[0].details == {"post": str(first.public_id)}


def test_a_fourth_pin_is_refused(new_post, officer):
    api = Api(officer)
    posts = [new_post() for _ in range(4)]
    for post in posts[:3]:
        assert api.put(_path(post, "pin")).status_code == 204
    assert error(api.put(_path(posts[3], "pin"))) == (409, "too_many_pins")
    assert api.put(_path(posts[0], "pin")).status_code == 204  # already pinned
    api.delete(_path(posts[0], "pin"))
    assert api.put(_path(posts[3], "pin")).status_code == 204


def test_a_pin_the_officer_cannot_see_gives_way(new_post, officer, author):
    api = Api(officer)
    hidden = new_post()
    for post in (hidden, new_post(), new_post()):
        api.put(_path(post, "pin"))
    other = add_user(hidden.clan)
    author.is_private = True
    author.save()
    posts = [new_post(author=other) for _ in range(4)]
    for post in posts[:3]:
        assert api.put(_path(post, "pin")).status_code == 204
        assert Post.objects.filter(clan_pinned_at__isnull=False).count() == 3
    assert error(api.put(_path(posts[3], "pin"))) == (409, "too_many_pins")
    hidden.refresh_from_db()
    assert hidden.clan_pinned_at is None
    assert ClanEvent.objects.filter(kind="post_unpinned", actor=officer).count() == 3


def test_removing_a_public_post_leaves_a_normal_public_post(new_post, officer):
    post = new_post()
    Api(officer).put(_path(post, "pin"))
    assert Api(officer).delete(_path(post)).status_code == 204
    post.refresh_from_db()
    assert (post.clan, post.clan_pinned_at, post.audience) == (None, None, "public")
    assert _sees(None, post)
    assert ClanEvent.objects.latest("id").kind == "post_removed"
    assert error(Api(officer).delete(_path(post))) == (404, "post_not_found")


def test_removing_a_members_only_post_hides_it_from_the_clan(new_post, officer, author):
    post = new_post(audience="clan")
    assert _sees(officer, post)
    assert Api(officer).delete(_path(post)).status_code == 204
    url = f"/api/posts/{post.public_id}"
    assert Api(officer).client.get(url).status_code == 404
    assert Api().client.get(url).status_code == 404
    opened = Api(author).client.get(url)
    assert (opened.status_code, opened.json()["clan"]) == (200, None)


def test_who_may_moderate(new_post, clan, author, officer):
    post = new_post()
    other_officer = add_user(make_clan(slug="beta"), "officer")
    for user, expected in (
        (None, (401, "not_authenticated")),
        (author, (403, "insufficient_role")),
        (other_officer, (403, "not_a_member")),
    ):
        api = Api(user)
        assert error(api.put(_path(post, "pin"))) == expected
        assert error(api.delete(_path(post, "pin"))) == expected
        assert error(api.delete(_path(post))) == expected
    # Nor through their own clan.
    path = f"beta/posts/{post.public_id}"
    for response in (
        Api(other_officer).put(f"{path}/pin"),
        Api(other_officer).delete(f"{path}/pin"),
        Api(other_officer).delete(path),
    ):
        assert error(response) == (404, "post_not_found")
    post.refresh_from_db()
    assert (post.clan, post.clan_pinned_at) == (clan, None)


def test_unknown_posts_and_clans(officer):
    api = Api(officer)
    assert error(api.put(_path(uuid4(), "pin"))) == (404, "post_not_found")
    assert error(api.get("nope/pinned")) == (404, "clan_not_found")


def test_suspended_clans_are_read_only(new_post, officer):
    post = new_post()
    api = Api(officer)
    api.put(_path(post, "pin"))
    Clan.objects.update(status="suspended")
    assert error(api.delete(_path(post))) == (403, "clan_suspended")
    assert error(api.delete(_path(post, "pin"))) == (403, "clan_suspended")
    assert _pinned(api) == ["Art"]
    assert error(Api().get("alpha/pinned")) == (404, "clan_not_found")
