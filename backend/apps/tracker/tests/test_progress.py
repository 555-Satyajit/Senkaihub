import pytest

from apps.tracker.models import UserProgress
from apps.tracker.tests.api_client import TrackerApi
from apps.tracker.tests.factories import SeriesFactory, watched
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["code"]


@pytest.fixture
def user():
    return UserFactory()


def test_progress_can_go_up_and_down(user):
    series, api = SeriesFactory(), TrackerApi(user)
    for unit in (5, 12, 3, 0):
        response = api.save(series.pk, unit)
        assert response.status_code == 200
        assert response.json()["unit"] == unit
        assert response.json()["source"] == "self"
    assert UserProgress.objects.get().unit == 0


def test_saving_by_hand_replaces_the_source(user):
    series = SeriesFactory()
    UserProgress.objects.create(user=user, series=series, unit=5, source="file")
    assert TrackerApi(user).save(series.pk, 6).json()["source"] == "self"


def test_only_a_confirmed_total_limits_progress(user):
    api = TrackerApi(user)
    hint = SeriesFactory(total_units=12)
    assert api.save(hint.pk, 13).status_code == 200
    assert api.save(hint.pk, 10_000).status_code == 200
    assert _error(api.save(hint.pk, 10_001)) == (400, "unit_too_high")
    assert _error(api.save(hint.pk, 10**30)) == (400, "unit_too_high")

    confirmed = SeriesFactory(total_units=12, total_confirmed=True)
    assert api.save(confirmed.pk, 12).status_code == 200
    refused = api.save(confirmed.pk, 13)
    assert _error(refused) == (400, "unit_too_high")
    assert refused.json()["message"] == "The last episode is 12."
    assert refused.json()["fields"] == {"unit": ["The last episode is 12."]}


@pytest.mark.parametrize("unit", [-1, "many", None, 1.5])
def test_units_that_are_not_whole_numbers(user, unit):
    assert TrackerApi(user).save(SeriesFactory().pk, unit).status_code == 422


@pytest.mark.parametrize("series_id", [0, 999, 2**63, 10**40])
def test_unknown_series(user, series_id):
    api = TrackerApi(user)
    assert _error(api.save(series_id, 1)) == (404, "series_not_found")
    assert _error(api.delete(series_id)) == (404, "series_not_found")


def test_a_series_no_longer_offered_still_takes_progress(user):
    """Its vaults stay open, so their members have to be able to move on."""
    assert TrackerApi(user).save(SeriesFactory(is_active=False).pk, 3).status_code == 200


def test_deleting_is_repeatable(user):
    series, api = SeriesFactory(), TrackerApi(user)
    watched(user, series, 4)
    other = watched(UserFactory(), series, 9)
    for _ in range(2):
        assert api.delete(series.pk).status_code == 204
    assert list(UserProgress.objects.all()) == [other]


def test_everyone_sees_only_their_own(user):
    series, other = SeriesFactory(), UserFactory()
    watched(other, series, 9)
    assert TrackerApi(user).progress().json() == []
    assert TrackerApi(user).save(series.pk, 2).json()["unit"] == 2
    assert [row["unit"] for row in TrackerApi(user).progress().json()] == [2]
    assert [row["unit"] for row in TrackerApi(other).progress().json()] == [9]
    assert "unit" not in TrackerApi(user).search().json()["items"][0]


def test_who_may_call_it():
    series = SeriesFactory()
    assert TrackerApi().progress().status_code == 401
    assert TrackerApi().save(series.pk, 1).status_code == 401
    assert TrackerApi().delete(series.pk).status_code == 401
    newcomer = TrackerApi(UserFactory(onboarded_at=None))
    assert _error(newcomer.progress()) == (403, "onboarding_required")
    assert _error(newcomer.save(series.pk, 1)) == (403, "onboarding_required")
    assert TrackerApi().search().status_code == 200


def test_a_long_list_takes_no_more_queries(user, django_assert_num_queries):
    for _ in range(10):
        watched(user, SeriesFactory(), 1)
    api = TrackerApi(user)
    api.progress()  # notes that the user is here, which happens once an hour
    with django_assert_num_queries(3):  # the session, the user and the list
        assert len(api.progress().json()) == 10
