"""Posting to a clan, and what the API says about a post's clan."""

import pytest
from django.core.cache import cache
from django.db import IntegrityError, connection, transaction
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.clans.models import Clan
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.posts.apex_services import rebuild_gallery_sets
from apps.posts.models import HallOfFameEntry, Post, PostCategory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

IMAGE_URL = "https://media.example.com/posts/1/art.webp"


@pytest.fixture
def category():
    return PostCategory.objects.create(name="Fan Art", slug="fan-art", is_gallery_eligible=True)


@pytest.fixture
def clan():
    return make_clan(slug="alpha", name="Alpha", tag="ALP")


def signed_in(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


def create(user, category, **fields):
    body = {"title": "Hi", "caption": "Text", "category_slug": category.slug, **fields}
    return signed_in(user).post("/api/posts/", body, content_type="application/json")


def error(response) -> tuple[int, str]:
    return response.status_code, response.json()["code"]


def make_post(author, category, **fields) -> Post:
    return Post.objects.create(author=author, category=category, title="Art", **fields)


@pytest.mark.parametrize("audience", ["public", "clan"])
def test_a_member_posts_to_their_clan(clan, category, audience):
    response = create(add_user(clan), category, clan_slug="alpha", audience=audience)
    assert response.status_code == 201
    data = response.json()
    assert data["clan"] == {"slug": "alpha", "name": "Alpha", "tag": "ALP", "crest_url": ""}
    assert data["audience"] == audience
    post = Post.objects.get()
    assert (post.clan, post.audience) == (clan, audience)


@pytest.mark.parametrize("slug", [None, "", "  "])
def test_without_a_clan_it_is_a_public_post(clan, category, slug):
    data = create(add_user(clan), category, clan_slug=slug).json()
    assert (data["clan"], data["audience"]) == (None, "public")


def test_who_cannot_post_to_a_clan(clan, category):
    member = add_user(clan)
    assert error(create(UserFactory(), category, clan_slug="alpha")) == (403, "not_a_member")
    other = leader_of(make_clan(slug="beta"))
    assert error(create(other, category, clan_slug="alpha")) == (403, "not_a_member")
    assert error(create(member, category, clan_slug="nope")) == (404, "clan_not_found")
    Clan.objects.filter(pk=clan.pk).update(status="suspended")
    assert error(create(member, category, clan_slug="alpha")) == (403, "clan_suspended")
    assert error(create(other, category, clan_slug="alpha")) == (404, "clan_not_found")
    Clan.objects.filter(pk=clan.pk).update(status="disbanded")
    assert error(create(member, category, clan_slug="alpha")) == (404, "clan_not_found")
    assert not Post.objects.exists()


def test_audience_rules(clan, category):
    member = add_user(clan)
    assert error(create(member, category, audience="clan")) == (400, "clan_required")
    assert error(
        create(member, category, clan_slug="alpha", audience="clan", include_in_gallery=True)
    ) == (400, "clan_only_not_in_gallery")
    assert create(member, category, clan_slug="alpha", audience="everyone").status_code == 422
    assert not Post.objects.exists()


def test_members_only_posts_never_get_into_the_gallery(clan, category):
    author = add_user(clan)
    post = make_post(author, category, clan=clan, audience="clan", image_url=IMAGE_URL)
    response = signed_in(author).patch(
        f"/api/posts/{post.public_id}",
        {"include_in_gallery": True},
        content_type="application/json",
    )
    assert error(response) == (400, "clan_only_not_in_gallery")
    with pytest.raises(IntegrityError), transaction.atomic():
        Post.objects.filter(pk=post.pk).update(include_in_gallery=True)


def test_editing_cannot_change_clan_or_audience(clan, category):
    author = add_user(clan)
    post = make_post(author, category, clan=clan, audience="clan")
    response = signed_in(author).patch(
        f"/api/posts/{post.public_id}",
        {"title": "New", "audience": "public", "clan_slug": None},
        content_type="application/json",
    )
    assert response.status_code == 200
    post.refresh_from_db()
    assert (post.title, post.clan, post.audience) == ("New", clan, "clan")


def test_admin_cannot_put_a_members_only_post_in_the_apex(clan, category, client):
    client.force_login(UserFactory(is_staff=True, is_superuser=True))
    post = make_post(add_user(clan), category, clan=clan, audience="clan", image_url=IMAGE_URL)

    url = reverse("admin:posts_post_change", args=[post.pk])
    form = {
        "category": category.pk,
        "title": "Art",
        "image_url": IMAGE_URL,
        "include_in_gallery": "on",
        "poll_options-TOTAL_FORMS": 0,
        "poll_options-INITIAL_FORMS": 0,
    }
    page = client.post(url, form)
    assert "can&#x27;t enter the Apex Gallery" in page.content.decode()

    entry = {
        "period_type": "weekly",
        "period_key": "2026-W20",
        "scope": "all",
        "rank": 1,
        "post": post.pk,
    }
    page = client.post(reverse("admin:posts_halloffameentry_add"), entry)
    assert "can&#x27;t enter the Hall of Fame" in page.content.decode()
    assert not HallOfFameEntry.objects.exists()


@pytest.mark.parametrize("status", ["suspended", "disbanded"])
def test_a_post_only_names_an_active_clan(clan, category, status):
    author = add_user(clan)
    post = make_post(author, category, clan=clan)
    url = f"/api/posts/{post.public_id}"
    assert Client().get(url).json()["clan"]["slug"] == "alpha"
    Clan.objects.filter(pk=clan.pk).update(status=status)
    for client in (Client(), signed_in(author)):
        assert client.get(url).json()["clan"] is None
        assert client.get("/api/posts/").json()["items"][0]["clan"] is None


def test_clan_feed(clan, category):
    member = add_user(clan)
    public = make_post(member, category, clan=clan)
    private = make_post(member, category, clan=clan, audience="clan")
    make_post(member, category)
    make_post(member, category, clan=make_clan(slug="beta"))

    def ids(client, slug="alpha"):
        items = client.get("/api/posts/", {"clan": slug}).json()["items"]
        return [item["public_id"] for item in items]

    assert ids(Client()) == [str(public.public_id)]
    assert ids(signed_in(leader_of(clan))) == [str(private.public_id), str(public.public_id)]
    assert error(Client().get("/api/posts/?clan=nope")) == (404, "clan_not_found")

    Clan.objects.filter(pk=clan.pk).update(status="suspended")
    assert error(Client().get("/api/posts/?clan=alpha")) == (404, "clan_not_found")
    assert len(ids(signed_in(member))) == 2


def test_clan_feed_tells_clans_with_the_same_slug_apart(clan, category):
    old = make_post(leader_of(clan), category, clan=clan)
    Clan.objects.filter(pk=clan.pk).update(
        status="disbanded", names_released_at="2026-01-01T00:00Z"
    )
    clan.memberships.all().delete()
    new = make_post(UserFactory(), category, clan=make_clan(slug="alpha"))
    items = Client().get("/api/posts/?clan=alpha").json()["items"]
    assert [item["public_id"] for item in items] == [str(new.public_id)]
    assert old.pk != new.pk


def _queries(client, url) -> int:
    with CaptureQueriesContext(
        connection,
    ) as queries:
        assert client.get(url).status_code == 200
    return len(queries)


def test_query_counts_do_not_grow_with_the_page(clan, category, fake_valkey, settings):
    """Every post is in a clan of its own, so a missing select_related shows up."""
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = settings.APEX_MIN_SHARDS_EARNED = 0
    viewer = signed_in(add_user(clan))

    def add_posts(count):
        for _ in range(count):
            other = make_clan()
            post = make_post(
                leader_of(other), category, clan=other, image_url=IMAGE_URL, include_in_gallery=True
            )
            rank = HallOfFameEntry.objects.count() + 1
            HallOfFameEntry.objects.create(
                period_type="weekly",
                period_key="2026-W20",
                scope="all",
                rank=rank,
                post=post,
                author=post.author,
                score=1,
                shards=1,
                comments=0,
                snapshot={},
                status="published",
            )
        rebuild_gallery_sets("top")

    urls = {
        "feed": "/api/posts/?limit={n}&category_slug=fan-art",
        "gallery": "/api/posts/apex/gallery?lane=top&limit={n}",
        "hall of fame": "/api/posts/apex/hall-of-fame?period_key=2026-W20",
    }
    add_posts(2)
    few = {name: _queries(viewer, url.format(n=18)) for name, url in urls.items()}
    add_posts(6)
    cache.clear()
    many = {name: _queries(viewer, url.format(n=19)) for name, url in urls.items()}
    assert many == few
    for name, url in urls.items():
        body = viewer.get(url.format(n=19)).json()
        rows = body["entries"] if "entries" in body else body["items"]
        posts = [row.get("post", row) for row in rows]
        assert len(posts) == 8 and all(post["clan"] for post in posts), name
