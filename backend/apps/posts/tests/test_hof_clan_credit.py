"""The Hall of Fame names the clan that a winner was in."""

import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.clans.membership_services import disband_clan
from apps.clans.models import Clan, ClanMembership
from apps.clans.safety_services import reset_name
from apps.clans.tests.factories import add_user, make_clan
from apps.posts.apex_keys import APEX_HOF_CACHE_VER_KEY, hof_entries_key
from apps.posts.apex_services import provisional_entry, save_manual_hof_entry
from apps.posts.models import HallOfFameEntry, Post, PostCategory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

KEY = "2026-W20"


@pytest.fixture
def clan():
    return make_clan(slug="alpha", name="Alpha", tag="ALP", crest_url="https://media.test/c.webp")


@pytest.fixture
def post(clan):
    category = PostCategory.objects.create(name="Art", slug="art")
    return Post.objects.create(author=add_user(clan), category=category, title="Art")


@pytest.fixture
def entry(post):
    entry = provisional_entry("weekly", KEY, "all", 1, (post, 9.0, 3, 0))
    entry.status = HallOfFameEntry.Status.PUBLISHED
    entry.save()
    return entry


def shown(client):
    response = client.get("/api/posts/apex/hall-of-fame", {"period_key": KEY})
    assert response.status_code == 200, response.content
    return response.json()["entries"][0]["clan"]


def test_computed_and_manual_entries_credit_the_authors_clan(clan, post, entry):
    other = make_clan()
    # The post went to another clan; its author's own clan gets the credit.
    Post.objects.filter(pk=post.pk).update(clan=other)
    manual = HallOfFameEntry(
        period_type="weekly", period_key=KEY, scope="art", rank=1, post=post, score=0
    )
    save_manual_hof_entry(manual, curated_by=None)
    for made in (entry, manual):
        made.refresh_from_db()
        assert (made.clan, made.clan_name, made.clan_tag) == (clan, "Alpha", "ALP")
    # Saved again after the author left: nobody is credited any more.
    ClanMembership.objects.filter(user=post.author).delete()
    save_manual_hof_entry(manual, curated_by=None)
    manual.refresh_from_db()
    assert (manual.clan, manual.clan_name, manual.clan_tag) == (None, "", "")


def test_an_author_without_a_clan():
    category = PostCategory.objects.create(name="Art", slug="art")
    post = Post.objects.create(author=UserFactory(), category=category, title="Art")
    assert provisional_entry("weekly", KEY, "all", 1, (post, 1.0, 1, 0)).clan is None


def test_the_clan_is_shown_as_it_is_now(client, clan, entry):
    assert shown(client) == {
        "slug": "alpha",
        "name": "Alpha",
        "tag": "ALP",
        "crest_url": "https://media.test/c.webp",
    }
    # Each of these works with the cached page too.
    Clan.objects.filter(pk=clan.pk).update(name="Alpha Prime")
    assert shown(client)["name"] == "Alpha Prime"
    Clan.objects.filter(pk=clan.pk).update(status="suspended")
    assert shown(client) is None
    Clan.objects.filter(pk=clan.pk).update(status="active")
    disband_clan(Clan.objects.get(pk=clan.pk))
    gone = {"slug": None, "name": "Alpha", "tag": "ALP", "crest_url": ""}
    assert shown(client) == gone
    Clan.objects.filter(pk=clan.pk).delete()
    cache.clear()
    assert shown(client) == gone


def test_a_private_creators_clan_is_hidden(client, post, entry):
    post.author.is_private = True
    post.author.save(update_fields=["is_private"])
    assert shown(client) is None


def test_a_name_that_an_admin_reset_does_not_come_back(
    client, clan, entry, django_capture_on_commit_callbacks
):
    shown(client)
    with django_capture_on_commit_callbacks(execute=True):
        new_name = reset_name(clan.pk, by=None)
    disband_clan(Clan.objects.get(pk=clan.pk))
    assert shown(client)["name"] == new_name


def test_pages_cached_before_clans_were_credited_still_open(client, entry):
    row = {
        "rank": 1,
        "score": 9.0,
        "shards": 3,
        "comments": 0,
        "snapshot": entry.snapshot,
        "post_id": entry.post_id,
        "author_id": entry.author_id,
        "awarded_at": timezone.now(),
    }
    cached = {"version": cache.get(APEX_HOF_CACHE_VER_KEY), "rows": [row]}
    cache.set(hof_entries_key("weekly", KEY, "all"), cached, None)
    assert shown(client) is None
