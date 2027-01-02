from datetime import timedelta

import pytest
from django.utils import timezone

from apps.clans.models import Clan
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import ClanFactory
from apps.flags.models import FeatureFlag

pytestmark = pytest.mark.django_db


def _names(**params) -> list[str]:
    return [clan["name"] for clan in Api().get(**params).json()["items"]]


def _all_pages(**params) -> list[str]:
    names, cursor = [], None
    while True:
        page = Api().get(**params, **({"cursor": cursor} if cursor else {})).json()
        names += [clan["name"] for clan in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            return names


def test_card_shape():
    ClanFactory(name="Alpha", slug="alpha", tag="ALP", motto="Hi", member_count=3)
    assert Api().get().json() == {
        "items": [
            {
                "slug": "alpha",
                "name": "Alpha",
                "tag": "ALP",
                "crest_url": "",
                "motto": "Hi",
                "focus": {"slug": "general", "name": "General"},
                "join_policy": "approval",
                "banner_url": "",
                "member_count": 3,
                "max_members": 50,
                "season_vp": None,
                "season_rank": None,
            }
        ],
        "next_cursor": None,
    }


def test_only_active_clans_are_listed():
    ClanFactory(name="Alpha")
    ClanFactory(status="suspended")
    ClanFactory(status="disbanded")
    assert _names() == ["Alpha"]


def test_search_and_focus():
    ClanFactory(name="Blue Lock", tag="BLU", focus__slug="art")
    ClanFactory(name="Deep blue", tag="SEA")
    ClanFactory(name="Titans", tag="AOT", focus__slug="art")
    assert set(_names(q="BLUE")) == {"Blue Lock", "Deep blue"}
    assert _names(q="aot") == ["Titans"]
    assert _names(q="ao") == []  # a tag has to match whole
    assert _names(q=" blue ", focus="art") == ["Blue Lock"]
    assert _names(q="%") == []
    assert _names(q="\x00aot") == ["Titans"]
    assert _names(focus="singing") == []
    for junk in ("a\x00", "a b", "x" * 41):
        assert error(Api().get(focus=junk)) == (422, "validation_error")


@pytest.mark.parametrize("sort", ["newest", "members"])
def test_pages_cover_everything_once_even_with_ties(sort):
    now = timezone.now()
    for n in range(7):
        clan = ClanFactory(name=f"Clan {n}", member_count=n // 3)
        Clan.objects.filter(pk=clan.pk).update(created_at=now - timedelta(days=n // 3))
    names = _all_pages(sort=sort, limit=2)
    expected = {
        "newest": ["Clan 2", "Clan 1", "Clan 0", "Clan 5", "Clan 4", "Clan 3", "Clan 6"],
        "members": ["Clan 6", "Clan 5", "Clan 4", "Clan 3", "Clan 2", "Clan 1", "Clan 0"],
    }
    assert names == expected[sort]


def test_invalid_cursor():
    ClanFactory.create_batch(3)
    newest = Api().get(limit=1).json()["next_cursor"]
    for bad in ("nope", "é", "bmV3ZXN0fHh8MQ==", newest[:-6]):
        assert error(Api().get(cursor=bad)) == (400, "invalid_cursor")
    # A cursor only works with the order it came from.
    assert error(Api().get(cursor=newest, sort="members")) == (400, "invalid_cursor")


@pytest.mark.parametrize("limit", [0, 51])
def test_limit_bounds(limit):
    assert error(Api().get(limit=limit)) == (422, "validation_error")


@pytest.mark.parametrize("size", [1, 20])
def test_constant_queries(size, django_assert_num_queries):
    ClanFactory.create_batch(size)
    api = Api()
    api.get()  # warms the feature flag cache
    with django_assert_num_queries(2):  # clans, their places in the season
        assert len(api.get().json()["items"]) == size


def test_flag_off():
    FeatureFlag.objects.create(key="clans", name="Clans", is_enabled=False)
    for path in ("", "alpha", "alpha/members"):
        assert error(Api().get(path)) == (400, "FEATURE_DISABLED")
