"""Focus tags come from the admin: which ones there are, their names and their order."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.clans.models import Clan, ClanFocus
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import ClanFactory, ClanFocusFactory, leader_of, make_clan
from apps.flags.models import FeatureFlag
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def tags():
    ClanFocusFactory(slug="general", order=2)
    ClanFocusFactory(slug="art", order=1)
    ClanFocusFactory(slug="old", order=0, is_active=False)


@pytest.fixture
def staff(client):
    client.force_login(get_user_model().objects.create_superuser("boss", "boss@example.com", "x"))
    return client


def _create(**data):
    return Api(UserFactory(trust_level=1)).post(data={"name": "Blue Lock", "tag": "BLU", **data})


def test_lists_active_tags_in_order(tags):
    assert Api().get("focuses").json() == [
        {"slug": "art", "name": "Art"},
        {"slug": "general", "name": "General"},
    ]


def test_is_behind_the_clans_flag(tags):
    FeatureFlag.objects.create(key="clans", name="clans", is_enabled=False)
    assert error(Api().get("focuses")) == (400, "FEATURE_DISABLED")


@pytest.mark.parametrize("slug", ["old", "singing"])
def test_a_clan_can_only_choose_an_active_tag(tags, slug):
    created = _create(focus=slug)
    assert error(created) == (400, "invalid_focus")
    assert list(created.json()["fields"]) == ["focus"]
    clan = make_clan(slug="alpha")
    edited = Api(leader_of(clan)).patch("alpha", {"focus": slug})
    assert error(edited) == (400, "invalid_focus")


def test_without_a_choice_it_is_general_or_else_the_first(tags):
    assert _create().json()["focus"]["slug"] == "general"
    ClanFocus.objects.filter(slug="general").update(is_active=False)
    assert _create(name="Red Lock", tag="RED").json()["focus"]["slug"] == "art"
    ClanFocus.objects.update(is_active=False)
    assert error(_create(name="No Lock", tag="NO")) == (400, "invalid_focus")


def test_a_clan_keeps_a_retired_tag_until_it_picks_another(tags):
    clan = make_clan(slug="alpha", focus=ClanFocus.objects.get(slug="old"))
    leader = Api(leader_of(clan))
    saved = leader.patch("alpha", {"motto": "New", "focus": "old"})
    assert (saved.status_code, saved.json()["focus"]["slug"]) == (200, "old")
    assert [card["slug"] for card in Api().get(focus="old").json()["items"]] == ["alpha"]
    assert leader.patch("alpha", {"focus": "art"}).json()["focus"]["slug"] == "art"
    assert error(leader.patch("alpha", {"focus": "old"})) == (400, "invalid_focus")


def test_renaming_shows_on_clans_at_once(tags):
    ClanFactory(slug="alpha", focus=ClanFocus.objects.get(slug="art"))
    ClanFocus.objects.filter(slug="art").update(name="Drawing")
    assert Api().get("alpha").json()["focus"] == {"slug": "art", "name": "Drawing"}


def test_admin_adds_a_tag_and_cannot_change_its_slug(tags, staff):
    data = {"name": "Music", "slug": "music", "is_active": "on", "order": 3}
    staff.post(reverse("admin:clans_clanfocus_add"), data)
    music = ClanFocus.objects.get(slug="music")
    change = reverse("admin:clans_clanfocus_change", args=[music.pk])
    assert staff.get(change).status_code == 200
    staff.post(change, {**data, "name": "Audio", "slug": "audio"})
    music.refresh_from_db()
    assert (music.name, music.slug) == ("Audio", "music")


def test_admin_cannot_delete_a_tag_in_use(tags, staff):
    used, unused = ClanFocus.objects.get(slug="art"), ClanFocus.objects.get(slug="old")
    ClanFactory(focus=used)
    for focus in (used, unused):
        staff.post(reverse("admin:clans_clanfocus_delete", args=[focus.pk]), {"post": "yes"})
    assert set(ClanFocus.objects.values_list("slug", flat=True)) == {"art", "general"}
    assert Clan.objects.get().focus == used
