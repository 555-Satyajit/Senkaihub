"""The Wikidata import, against a real answer saved in data/wikidata.json. Nothing reaches the
network."""

import json
from io import StringIO
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest
from django.core.management import CommandError, call_command

from apps.tracker import wikidata
from apps.tracker.models import Series, SeriesExternalId
from apps.tracker.tests.factories import SeriesFactory, add_mal_id

pytestmark = pytest.mark.django_db

SAVED = json.loads((Path(__file__).parent / "data" / "wikidata.json").read_text())
SPY_ANIME, SOLO, BLOOD = "Q117455980", "Q125221706", "Q50620988"
SPY_MANGA, UNTITLED, MIXED = "Q65231576", "Q142071827", "Q518169"


def _row(saved: str, item_id: str) -> dict:
    rows = SAVED[saved]["results"]["bindings"]
    return next(row for row in rows if row["item"]["value"].endswith(f"/{item_id}"))


@pytest.fixture
def service(monkeypatch):
    """Answers the import's queries. `failures` are sent first, one per request."""

    class Service:
        def __init__(self):
            self.answers = json.loads(json.dumps(SAVED))
            self.failures, self.queries, self.waits = [], [], []

        def set(self, saved: str, item_id: str, name: str, value: str) -> None:
            rows = self.answers[saved]["results"]["bindings"]
            row = next(row for row in rows if row["item"]["value"].endswith(f"/{item_id}"))
            row[name] = {"type": "literal", "value": value}

        def handle(self, request):
            if self.failures:
                failure = self.failures.pop(0)
                if isinstance(failure, Exception):
                    raise failure
                return failure
            query = parse_qs(request.content.decode())["query"][0]
            self.queries.append(query)
            kind = "anime" if "P4086" in query else "manga"
            if "VALUES" not in query:
                return httpx.Response(200, json=self.answers[f"{kind}_ids"])
            answer = self.answers[f"{kind}_details"]
            rows = [
                row
                for row in answer["results"]["bindings"]
                if f"wd:{row['item']['value'].rsplit('/', 1)[-1]} " in query
            ]
            return httpx.Response(200, json={"results": {"bindings": rows}})

    fake = Service()
    transport = httpx.MockTransport(fake.handle)
    monkeypatch.setattr(wikidata, "_client", lambda: httpx.Client(transport=transport))
    monkeypatch.setattr(wikidata.time, "sleep", fake.waits.append)
    return fake


def _run(**options) -> str:
    out = StringIO()
    call_command("import_wikidata_series", stdout=out, **options)
    return out.getvalue()


def test_import(service):
    output = _run()
    assert "4 created, 0 updated, 0 unchanged, 2 skipped." in output
    assert f"no English label: 1 ({UNTITLED})" in output
    assert f"both an anime and a manga: 1 ({MIXED})" in output

    spy = Series.objects.get(wikidata_id=SPY_ANIME)
    assert (spy.title, spy.kind, spy.total_units) == ("Spy × Family, season 1", "anime", 25)
    assert spy.title_native.startswith("SPY×FAMILY")
    assert not (spy.total_confirmed or spy.is_curated)
    assert set(spy.external_ids.values_list("provider", "kind", "external_id")) == {
        ("mal", "anime", "50265"),
        ("mal", "anime", "50602"),
        ("anilist", "anime", "140960"),
        ("anilist", "anime", "142838"),
    }
    manga = Series.objects.get(wikidata_id=SPY_MANGA)
    assert (manga.kind, manga.total_units) == ("manga", None)


def test_totals_that_are_missing_or_disagree_stay_empty(service):
    _run()
    assert _row("anime_details", BLOOD)["totals"]["value"] == "24|26"
    totals = dict(Series.objects.values_list("wikidata_id", "total_units"))
    assert totals[BLOOD] is None
    assert totals[SOLO] is None


def test_running_again_adds_nothing(service):
    _run()
    before = set(Series.objects.values_list("pk", flat=True)), SeriesExternalId.objects.count()
    assert "0 created, 0 updated, 4 unchanged, 2 skipped." in _run()
    after = set(Series.objects.values_list("pk", flat=True)), SeriesExternalId.objects.count()
    assert after == before


def test_changes_on_wikidata_are_taken_over(service):
    _run()
    service.set("anime_details", SOLO, "totals", "12")
    service.set("anime_details", SPY_ANIME, "mal", "50265|50602|99999")
    assert "0 created, 2 updated, 2 unchanged" in _run()
    assert Series.objects.get(wikidata_id=SOLO).total_units == 12
    assert SeriesExternalId.objects.filter(external_id="99999").exists()


def test_curated_series_are_left_alone(service):
    mine = SeriesFactory(
        title="My title", wikidata_id=SPY_ANIME, total_units=12, is_curated=True, kind="anime"
    )
    assert f"edited by an admin: 1 ({SPY_ANIME})" in _run()
    mine.refresh_from_db()
    assert (mine.title, mine.total_units) == ("My title", 12)
    assert not mine.external_ids.exists()


def test_a_series_does_not_change_between_anime_and_manga(service):
    """Progress and vaults count in its old unit."""
    old = SeriesFactory(title="Old", wikidata_id=SPY_ANIME, kind="manga")
    assert f"changed between anime and manga: 1 ({SPY_ANIME})" in _run()
    old.refresh_from_db()
    assert (old.title, old.kind) == ("Old", "manga")


def test_an_id_of_another_series_is_skipped_and_reported(service):
    other = add_mal_id(SeriesFactory(title="By hand", is_curated=True), 50265)
    assert f"mal anime 50265 ({SPY_ANIME})" in _run()
    assert SeriesExternalId.objects.get(provider="mal", external_id="50265").series == other
    spy = Series.objects.get(wikidata_id=SPY_ANIME)
    assert list(spy.external_ids.filter(provider="mal").values_list("external_id", flat=True)) == [
        "50602"
    ]


def test_two_new_items_with_the_same_id(service):
    service.set("anime_details", SOLO, "mal", "50265")
    assert "belong to another series: 1" in _run()
    assert SeriesExternalId.objects.filter(provider="mal", external_id="50265").count() == 1


def test_an_item_that_became_mixed_is_not_touched(service):
    old = SeriesFactory(title="Old", wikidata_id=MIXED)
    _run()
    old.refresh_from_db()
    assert old.title == "Old"


def test_long_labels_are_cut(service):
    service.set("anime_details", SOLO, "title", "a" * 300)
    _run()
    assert Series.objects.get(wikidata_id=SOLO).title == "a" * 200


def test_limit(service):
    """Per kind, and the same items every time."""
    assert "2 created" in _run(limit=1)
    assert set(Series.objects.values_list("wikidata_id", flat=True)) == {BLOOD, SPY_MANGA}
    assert "0 created" in _run(limit=1)
    with pytest.raises(CommandError):
        _run(limit=0)


def test_details_are_asked_for_in_pages(service, monkeypatch):
    monkeypatch.setattr(wikidata, "ITEMS_PER_QUERY", 2)
    _run()
    assert len(service.queries) == 2 + 2 + 1


def test_a_busy_service_is_asked_again(service):
    service.failures = [
        httpx.Response(429, headers={"Retry-After": "7"}),
        httpx.Response(503),
        httpx.ReadTimeout("slow"),
        httpx.Response(200, text='{"results": {"bindings": ['),  # cut off
    ]
    assert "4 created" in _run()
    assert service.waits == [7, 4, 8, 16]


def test_giving_up_keeps_what_was_saved(service, monkeypatch):
    original = wikidata.fetch_items

    def fail_on_manga(kind, ids):
        if kind == "manga":
            service.failures = [httpx.Response(500)] * wikidata.ATTEMPTS
        return original(kind, ids)

    monkeypatch.setattr(wikidata, "fetch_items", fail_on_manga)
    with pytest.raises(CommandError, match="HTTP 500"):
        _run()
    assert Series.objects.filter(kind="anime").count() == 3


def test_a_refused_query_is_not_repeated(service):
    service.failures = [httpx.Response(403)]
    with pytest.raises(CommandError, match="HTTP 403"):
        _run()
    assert service.waits == []


def test_requests_identify_nobody():
    with wikidata._client() as client:
        assert client.headers["User-Agent"] == "series-catalogue-import/1.0"
        assert "From" not in client.headers
