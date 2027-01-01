"""A sealed war entry is for its artist and those who choose the lineup. No list shows it."""

import pytest
from django.db import IntegrityError, transaction
from django.test import Client
from django.utils import timezone

from apps.clans.models import ClanRole
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.posts.apex_services import rank_hall_of_fame, save_manual_hof_entry
from apps.posts.models import HallOfFameEntry, Post, PostCategory, SoulShard
from apps.posts.periods import period_key_for
from apps.posts.selectors import _visibility_q
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


@pytest.fixture
def artist(clan):
    return add_user(clan, username="artist")


@pytest.fixture
def post(clan, artist):
    category = PostCategory.objects.create(name="Fan Art", slug="fan-art", is_gallery_eligible=True)
    return Post.objects.create(
        author=artist,
        category=category,
        clan=clan,
        audience="sealed",
        title="Secret",
        image_url="https://media.example.com/posts/1/art.webp",
    )


def _client(user=None) -> Client:
    client = Client()
    if user is not None:
        client.force_login(user)
    return client


def _open(user, post) -> int:
    return _client(user).get(f"/api/posts/{post.public_id}").status_code


def test_who_can_open_it(clan, artist, post):
    assert _open(artist, post) == 200
    assert _open(leader_of(clan), post) == 200
    assert _open(add_user(clan, ClanRole.CO_LEADER), post) == 200
    for user in (
        None,
        UserFactory(),
        add_user(clan),
        add_user(clan, ClanRole.OFFICER),
        leader_of(make_clan()),
    ):
        assert _open(user, post) == 404


def test_it_is_never_matched_through_a_missing_clan(post):
    Post.objects.filter(pk=post.pk).update(clan=None)
    for viewer in (None, UserFactory()):
        assert not Post.objects.filter(_visibility_q(viewer)).exists()


def test_no_feed_shows_it_to_anyone(clan, artist, post):
    Post.objects.filter(pk=post.pk).update(clan_pinned_at=timezone.now())
    for user in (None, artist, leader_of(clan), add_user(clan)):
        client = _client(user)
        for params in ({}, {"clan": "alpha"}, {"author": "artist"}, {"category": "fan-art"}):
            assert client.get("/api/posts/", params).json()["items"] == []
        assert client.get("/api/clans/alpha/pinned").json() == []


def test_clients_cannot_seal_a_post(clan, artist, post):
    data = {"title": "T", "caption": "C", "category_slug": "fan-art", "clan_slug": "alpha"}
    response = _client(artist).post(
        "/api/posts/", {**data, "audience": "sealed"}, content_type="application/json"
    )
    assert error(response) == (422, "validation_error")
    shown = _client(artist).get(f"/api/posts/{post.public_id}").json()
    assert shown["audience"] == "sealed"


def test_leaders_cannot_pin_it_or_take_it_out(clan, post):
    api, path = Api(leader_of(clan)), f"alpha/posts/{post.public_id}"
    for response in (api.put(f"{path}/pin"), api.delete(f"{path}/pin"), api.delete(path)):
        assert error(response) == (409, "post_in_war")
    officer = Api(add_user(clan, ClanRole.OFFICER))
    assert error(officer.delete(path)) == (404, "post_not_found")
    post.refresh_from_db()
    assert (post.clan, post.clan_pinned_at) == (clan, None)


def test_it_stays_out_of_the_apex(artist, post, settings):
    with pytest.raises(IntegrityError), transaction.atomic():
        Post.objects.filter(pk=post.pk).update(include_in_gallery=True)
    response = _client(artist).patch(
        f"/api/posts/{post.public_id}",
        {"include_in_gallery": True},
        content_type="application/json",
    )
    assert error(response) == (400, "clan_only_not_in_gallery")

    settings.APEX_HOF_MIN_UNIQUE_SHARDERS = 1
    settings.APEX_MIN_ACCOUNT_AGE_DAYS = settings.APEX_MIN_SHARDS_EARNED = 0
    SoulShard.objects.create(post=post, user=UserFactory(), counts_for_apex=True)
    week = period_key_for("weekly", timezone.now())
    assert rank_hall_of_fame("weekly", week)["all"] == []
    Post.objects.filter(pk=post.pk).update(audience="public")
    assert len(rank_hall_of_fame("weekly", week)["all"]) == 1
    Post.objects.filter(pk=post.pk).update(audience="sealed")
    entry = HallOfFameEntry(
        period_type="weekly", period_key=week, scope="all", rank=1, post=post, score=1
    )
    with pytest.raises(RuleViolation, match="Members-only"):
        save_manual_hof_entry(entry, curated_by=None)
