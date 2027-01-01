"""Importing progress from a spreadsheet. Every list here is made up."""

import pytest

from apps.clans.tests.factories import ClanVaultFactory, add_user, leader_of, make_clan
from apps.flags.models import FeatureFlag
from apps.posts.models import Post, PostCategory
from apps.tracker import import_services, list_files
from apps.tracker.list_files import parse_unit
from apps.tracker.models import UserProgress
from apps.tracker.tests.api_client import TrackerApi
from apps.tracker.tests.factories import SeriesFactory, watched
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return UserFactory()


@pytest.fixture
def api(user):
    return TrackerApi(user)


def read(api, data, **options) -> dict:
    response = api.read_list(data, **options)
    assert response.status_code == 200, response.content
    return response.json()


def reasons(body: dict) -> list[tuple[str, str]]:
    return [(row["title"], row["reason"]) for row in body["unmatched"]]


def refused(response) -> tuple[int, str]:
    return response.status_code, response.json()["code"]


def units(user) -> dict[int, tuple[int, str]]:
    return {row.series_id: (row.unit, row.source) for row in UserProgress.objects.filter(user=user)}


@pytest.mark.parametrize(
    ("text", "unit"),
    [("12", 12), (" 12.0 ", 12), ("12/24", 12), ("12 / ?", 12), ("0", 0), ("10000", 10_000)],
)
def test_plain_numbers_are_progress(text, unit):
    assert parse_unit(text) == unit


@pytest.mark.parametrize("text", ["", "S2 E5", "2x05", "12.5", "-3", "1e3", "10001", "٣", "12 24"])
def test_anything_else_is_not_interpreted(text):
    assert parse_unit(text) is None


class TestReading:
    def test_matches_whole_titles_and_saves_nothing(self, api, user):
        frieren = SeriesFactory(
            title="Frieren: Beyond Journey's End", title_native="葬送のフリーレン"
        )
        spy = SeriesFactory(title="Spy × Family")
        watched(user, spy, 3)
        body = read(
            api,
            "Title,Progress\nfrieren - beyond journeys end,12/28\nSPY x FAMILY,5\nFrieren,20\n",
        )
        assert [(m["series"]["id"], m["unit"], m["current_unit"]) for m in body["matches"]] == [
            (frieren.pk, 12, 0),
            (spy.pk, 5, 3),
        ]
        assert reasons(body) == [("Frieren", "not_found")]
        assert units(user) == {spy.pk: (3, "self")}

    def test_kinds_have_their_own_series(self, api):
        anime, manga = (
            SeriesFactory(title="Dandadan"),
            SeriesFactory(title="Dandadan", kind="manga"),
        )
        rows = "name;type;watched\nDandadan;TV;4\nDandadan;Manga;90\nDandadan;Novel;7\n"
        body = read(api, rows)
        assert {m["series"]["id"]: m["unit"] for m in body["matches"]} == {
            anime.pk: 4,
            manga.pk: 90,
        }
        assert reasons(body) == [("Dandadan", "not_found")]
        only_manga = read(api, "title,progress\nDandadan,90\n", default_kind="manga")
        assert [m["series"]["id"] for m in only_manga["matches"]] == [manga.pk]

    def test_unclear_entries_are_reported_and_not_guessed(self, api):
        for _ in range(2):
            SeriesFactory(title="Hunter × Hunter")
        SeriesFactory(title="Mushishi")
        SeriesFactory(title="Monster")
        rows = "title,progress\nHunter x Hunter,9\nMushishi,3\nMushishi,8\nMonster,S1 E4\n"
        body = read(api, rows)
        assert body["matches"] == []
        assert sorted(reasons(body)) == [
            ("Hunter x Hunter", "several_series"),
            ("Monster", "unclear_progress"),
            ("Mushishi", "repeated"),
        ]

    def test_leaves_out_what_would_change_nothing(self, api, user):
        ahead, same = SeriesFactory(title="Ahead"), SeriesFactory(title="Same")
        watched(user, ahead, 10)
        watched(user, same, 4)
        body = read(api, "title,progress\nAhead,2\nSame,4\n")
        assert (body["matches"], body["already_count"]) == ([], 2)

    def test_stops_at_a_confirmed_total(self, api):
        SeriesFactory(title="Short", total_units=12, total_confirmed=True)
        assert read(api, "title,progress\nShort,99\n")["matches"][0]["unit"] == 12

    def test_asks_for_columns_it_does_not_know(self, api):
        series = SeriesFactory(title="Bebop")
        rows = "Was,Wie weit\nBebop,7\n"
        body = read(api, rows)
        assert body["column_names"] == ["Was", "Wie weit"]
        assert body["columns"] == {"title": None, "unit": None, "kind": None}
        assert (body["matches"], body["unmatched_count"]) == ([], 0)
        picked = read(api, rows, title=0, unit=1)
        assert [(m["series"]["id"], m["unit"]) for m in picked["matches"]] == [(series.pk, 7)]

    @pytest.mark.parametrize(
        ("header", "column"),
        [
            ("Title,Episodes,My progress", 2),
            ("Title,Episodes,Last watched", 2),
            ("Title,Chapters,Status", None),
        ],
    )
    def test_never_takes_the_length_of_a_series_for_progress(self, api, header, column):
        SeriesFactory(title="Frieren")
        body = read(api, f"{header}\nFrieren,28,3\n")
        assert body["columns"]["unit"] == column
        assert [match["unit"] for match in body["matches"]] == ([3] if column else [])

    @pytest.mark.parametrize("columns", [{"title": 0, "unit": 0}, {"title": 0, "unit": 9}])
    def test_refuses_impossible_columns(self, api, columns):
        response = api.read_list("a,b\nx,1\n", **columns)
        assert refused(response) == (400, "invalid_columns")

    def test_reads_spreadsheet_exports(self, api):
        SeriesFactory(title="Bebop, the Movie")
        text = '\ufeffTitle;Progress\r\n"Bebop, the Movie";1\r\n;\r\n'
        for data in (text.encode(), text.lstrip("\ufeff").encode("utf-16")):
            assert read(api, data)["matches"][0]["unit"] == 1

    def test_shows_at_most_fifty_unmatched(self, api):
        body = read(api, "title,progress\n" + "".join(f"Nothing {n},1\n" for n in range(60)))
        assert (body["unmatched_count"], len(body["unmatched"])) == (60, 50)

    @pytest.mark.parametrize(
        ("data", "code"),
        [
            (b" \n ", "invalid_file"),
            (b"title,progress\n", "invalid_file"),
            (b"just one column\nx\n", "invalid_file"),
            (b"title,progress\n\xff\xfe\xfa,1\n", "invalid_file"),
            (b"title,progress\na\x00b,1\n", "invalid_file"),
            (b'title,progress\n"' + b"x" * 200_000 + b'",1\n', "invalid_file"),
            (b"\x1f\x8b\x08\x00", "unsupported_file"),
            (b"PK\x03\x04", "unsupported_file"),
            (b'<?xml version="1.0"?><myanimelist/>', "unsupported_file"),
            (b'{"lists": []}', "unsupported_file"),
        ],
    )
    def test_refuses_what_it_cannot_read(self, api, data, code):
        response = api.read_list(data)
        assert refused(response) == (400, code)
        assert response.json()["fields"].keys() == {"file"}

    def test_limits_size_and_rows(self, api, monkeypatch):
        monkeypatch.setattr(import_services, "MAX_BYTES", 30)
        assert refused(api.read_list("title,progress\n" + "x" * 40)) == (413, "file_too_large")
        monkeypatch.setattr(list_files, "MAX_ENTRIES", 1)
        assert refused(api.read_list("title,progress\na,1\nb,1\n")) == (400, "too_many_entries")

    def test_the_number_of_queries_does_not_grow(self, api, django_assert_max_num_queries):
        rows = "".join(f"{SeriesFactory().title},3\n" for _ in range(40))
        with django_assert_max_num_queries(8):
            assert len(read(api, "title,progress\n" + rows)["matches"]) == 40


class TestApplying:
    def test_raises_progress_and_never_lowers_it(self, api, user):
        new, behind, ahead = SeriesFactory(), SeriesFactory(), SeriesFactory()
        watched(user, behind, 3)
        watched(user, ahead, 20)
        entries = {new.pk: 5, behind.pk: 8, ahead.pk: 2}
        response = api.import_list(entries)
        assert response.json() == {"updated": 2, "unchanged": 1, "unlocks": 0}
        expected = {new.pk: (5, "file"), behind.pk: (8, "file"), ahead.pk: (20, "self")}
        assert units(user) == expected
        again = api.import_list(entries)
        assert again.json() == {"updated": 0, "unchanged": 3, "unlocks": 0}

    def test_sets_when_it_changed(self, api, user):
        series = SeriesFactory()
        before = watched(user, series, 1).updated_at
        api.import_list({series.pk: 2})
        assert UserProgress.objects.get(user=user).updated_at > before

    def test_stops_at_a_confirmed_total(self, api, user):
        series = SeriesFactory(total_units=12, total_confirmed=True)
        api.import_list({series.pk: 500})
        assert units(user) == {series.pk: (12, "file")}

    def test_saves_all_or_nothing(self, api, user):
        response = api.import_list({SeriesFactory().pk: 5, 999_999: 5})
        assert refused(response) == (404, "series_not_found")
        assert units(user) == {}

    def test_refuses_a_series_twice(self, api):
        entry = {"series_id": SeriesFactory().pk, "unit": 1}
        response = api.client.post(
            "/api/tracker/me/import",
            {"entries": [entry, entry], "dry_run": False},
            content_type="application/json",
        )
        assert refused(response) == (400, "duplicate_series")

    def test_a_dry_run_counts_the_same_and_saves_nothing(self):
        clan = make_clan()
        user, author = add_user(clan), leader_of(clan)
        vault = ClanVaultFactory(clan=clan)
        category = PostCategory.objects.create(name="Discussion", slug="talk")
        for writer, unit in ((author, 4), (author, 8), (author, 9), (user, 8)):
            Post.objects.create(
                author=writer,
                category=category,
                clan=clan,
                audience="clan",
                vault=vault,
                unlock_unit=unit,
                title="t",
                caption="c",
            )
        watched(user, vault.series, 4)
        api, entries = TrackerApi(user), {vault.series_id: 8, SeriesFactory().pk: 1}
        dry = api.import_list(entries, dry_run=True).json()
        assert units(user) == {vault.series_id: (4, "self")}
        assert dry == {"updated": 2, "unchanged": 0, "unlocks": 1}
        assert api.import_list(entries).json() == dry

        FeatureFlag.objects.update_or_create(key="clans.vaults", defaults={"is_enabled": False})
        assert api.import_list({vault.series_id: 9}).json()["unlocks"] == 0


class TestAccess:
    def test_needs_an_onboarded_account(self):
        assert TrackerApi().read_list("a,b\n").status_code == 401
        assert TrackerApi().import_list({1: 1}).status_code == 401

    def test_limits_requests_per_hour(self, api, monkeypatch):
        monkeypatch.setattr(import_services, "REQUESTS_PER_HOUR", 2)
        series = SeriesFactory()
        assert api.read_list("title,progress\nx,1\n").status_code == 200
        assert api.import_list({series.pk: 1}, dry_run=True).status_code == 200
        assert refused(api.import_list({series.pk: 1})) == (429, "too_many_imports")
        assert TrackerApi(UserFactory()).read_list("title,progress\nx,1\n").status_code == 200
