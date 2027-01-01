import pytest

from apps.tracker.models import Series
from apps.tracker.tests.api_client import TrackerApi
from apps.tracker.tests.factories import SeriesFactory, add_mal_id

pytestmark = pytest.mark.django_db


def _titles(**params) -> list[str]:
    response = TrackerApi().search(**params)
    assert response.status_code == 200
    return [item["title"] for item in response.json()["items"]]


def test_exact_titles_come_first_then_prefixes():
    for title in ("My Naruto Story", "Naruto Shippuden", "Naruto", "Bleach"):
        SeriesFactory(title=title)
    assert _titles(q="naruto") == ["Naruto", "Naruto Shippuden", "My Naruto Story"]


def test_native_titles_match_too():
    SeriesFactory(title="Attack on Titan", title_native="進撃の巨人")
    assert _titles(q="進撃") == ["Attack on Titan"]


@pytest.mark.parametrize("q", ["spy x family", "Spy × Family"])
def test_a_multiplication_sign_can_be_typed_as_an_x(q):
    SeriesFactory(title="Spy × Family")
    SeriesFactory(title="Family Guy")
    assert _titles(q=q) == ["Spy × Family"]


def test_kind_and_inactive_series():
    SeriesFactory(title="Monster")
    SeriesFactory(title="Monster", kind="manga")
    SeriesFactory(title="Monster Gone", is_active=False)
    assert len(_titles(q="monster")) == 2
    response = TrackerApi().search(q="monster", kind="manga")
    assert [item["kind"] for item in response.json()["items"]] == ["manga"]
    assert TrackerApi().search(kind="novel").status_code == 422


def test_pages_hold_every_series_once():
    """Across match ranks, and with the cursor's own separator in the titles."""
    SeriesFactory.create_batch(15, title="One | Two")
    SeriesFactory.create_batch(15, title="One")
    SeriesFactory.create_batch(15, title="The One")
    seen, cursor = [], None
    while True:
        page = TrackerApi().search(q="one", **({"cursor": cursor} if cursor else {})).json()
        seen += page["items"]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(seen) == len({item["id"] for item in seen}) == 45
    titles = [item["title"] for item in seen]
    assert titles == ["One"] * 15 + ["One | Two"] * 15 + ["The One"] * 15


def test_odd_input():
    SeriesFactory(title="Bleach")
    assert _titles(q="ble\x00ach") == ["Bleach"]
    assert _titles(q="%") == []
    assert TrackerApi().search(q="a" * 101).status_code == 422
    response = TrackerApi().search(cursor="nonsense")
    assert (response.status_code, response.json()["code"]) == (400, "invalid_cursor")


def _form(**changes) -> dict:
    return {
        "title": "Bleach",
        "kind": "anime",
        "is_active": "on",
        "external_ids-TOTAL_FORMS": "0",
        "external_ids-INITIAL_FORMS": "0",
        **changes,
    }


def test_saving_in_the_admin_marks_a_series_curated(admin_client):
    add = "/admin/tracker/series/add/"
    assert admin_client.post(add, _form()).status_code == 302
    # Two without a Wikidata id don't collide.
    assert admin_client.post(add, _form()).status_code == 302
    assert Series.objects.filter(is_curated=True, wikidata_id=None).count() == 2

    imported = SeriesFactory(title="Imported", wikidata_id="Q1")
    path = f"/admin/tracker/series/{imported.pk}/change/"
    changes = {"wikidata_id": "Q1", "total_units": "12", "total_confirmed": "on"}
    assert admin_client.post(path, _form(**changes)).status_code == 302
    imported.refresh_from_db()
    assert imported.is_curated and imported.total_confirmed and imported.total_units == 12


def test_a_total_cannot_be_confirmed_without_one(admin_client):
    response = admin_client.post("/admin/tracker/series/add/", _form(total_confirmed="on"))
    assert b"Enter the total before confirming it." in response.content
    assert not Series.objects.exists()


def test_admin_filters(admin_client):
    SeriesFactory(title="Without total")
    SeriesFactory(title="Unconfirmed", total_units=12)
    two = SeriesFactory(title="Two entries", total_units=25, total_confirmed=True)
    add_mal_id(two, 1, 2)
    for value, title in {
        "no_total": "Without total",
        "unconfirmed": "Unconfirmed",
        "several_mal": "Two entries",
    }.items():
        response = admin_client.get("/admin/tracker/series/", {"check": value})
        assert [series.title for series in response.context["cl"].result_list] == [title]
