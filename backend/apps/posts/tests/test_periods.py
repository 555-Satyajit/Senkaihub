from datetime import UTC, datetime, timedelta, timezone

import pytest

from apps.posts.periods import (
    PeriodType,
    is_valid_period_key,
    latest_closed_period_key,
    period_bounds,
    period_key_for,
    previous_period_key,
)

IST = timezone(timedelta(hours=5, minutes=30))


@pytest.mark.parametrize(
    ("period_type", "moment", "expected"),
    [
        ("weekly", datetime(2026, 12, 11, 10, 0, tzinfo=UTC), "2026-W50"),
        ("weekly", datetime(2026, 12, 31, 23, 59, tzinfo=UTC), "2026-W53"),
        ("weekly", datetime(2027, 1, 1, 0, 0, tzinfo=UTC), "2026-W53"),
        ("weekly", datetime(2027, 1, 4, 0, 0, tzinfo=UTC), "2027-W01"),
        ("monthly", datetime(2026, 12, 15, 12, 0, tzinfo=UTC), "2026-12"),
        ("yearly", datetime(2026, 12, 31, 23, 59, tzinfo=UTC), "2026"),
        # IST (+05:30) 2027-01-01 02:00 is 2026-12-31 20:30 UTC
        ("monthly", datetime(2027, 1, 1, 2, 0, tzinfo=IST), "2026-12"),
        ("yearly", datetime(2027, 1, 1, 2, 0, tzinfo=IST), "2026"),
        # IST (+05:30) 2027-01-04 03:00 is 2027-01-03 21:30 UTC (still 2026-W53)
        ("weekly", datetime(2027, 1, 4, 3, 0, tzinfo=IST), "2026-W53"),
    ],
)
def test_period_key_for(period_type: PeriodType, moment: datetime, expected: str):
    assert period_key_for(period_type, moment) == expected


def test_period_key_for_rejects_naive_datetime():
    with pytest.raises(ValueError, match="timezone-aware"):
        period_key_for("weekly", datetime(2026, 12, 11, 10, 0))


@pytest.mark.parametrize(
    ("period_type", "key", "expected_start", "expected_end"),
    [
        (
            "weekly",
            "2026-W53",
            datetime(2026, 12, 28, 0, 0, tzinfo=UTC),
            datetime(2027, 1, 4, 0, 0, tzinfo=UTC),
        ),
        (
            "monthly",
            "2026-12",
            datetime(2026, 12, 1, 0, 0, tzinfo=UTC),
            datetime(2027, 1, 1, 0, 0, tzinfo=UTC),
        ),
        (
            "yearly",
            "2026",
            datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
            datetime(2027, 1, 1, 0, 0, tzinfo=UTC),
        ),
    ],
)
def test_period_bounds(
    period_type: PeriodType, key: str, expected_start: datetime, expected_end: datetime
):
    start, end = period_bounds(period_type, key)
    assert (start, end) == (expected_start, expected_end)
    assert start.tzinfo is UTC
    assert end.tzinfo is UTC


@pytest.mark.parametrize(
    ("period_type", "key", "expected"),
    [
        ("weekly", "2027-W01", "2026-W53"),
        ("monthly", "2027-01", "2026-12"),
        ("yearly", "2027", "2026"),
    ],
)
def test_previous_period_key(period_type: PeriodType, key: str, expected: str):
    assert previous_period_key(period_type, key) == expected


def test_latest_closed_period_key():
    assert (
        latest_closed_period_key("weekly", datetime(2026, 12, 14, 0, 15, tzinfo=UTC)) == "2026-W50"
    )
    assert latest_closed_period_key("monthly", datetime(2027, 1, 1, 0, 0, tzinfo=UTC)) == "2026-12"
    assert latest_closed_period_key("yearly", datetime(2027, 1, 1, 0, 0, tzinfo=UTC)) == "2026"


@pytest.mark.parametrize(
    ("period_type", "bad_key"),
    [
        ("weekly", "2026-W54"),
        ("weekly", "2025-W53"),
        ("weekly", "2026-W00"),
        ("weekly", "2026-12"),
        ("monthly", "2026-13"),
        ("monthly", "2026-00"),
        ("monthly", "2026-W50"),
        ("yearly", "26"),
        ("yearly", "2026-12"),
    ],
)
def test_invalid_period_keys_rejected(period_type: PeriodType, bad_key: str):
    assert is_valid_period_key(period_type, bad_key) is False
    with pytest.raises(ValueError):
        period_bounds(period_type, bad_key)


def test_is_valid_period_key_true_cases():
    assert is_valid_period_key("weekly", "2026-W53") is True
    assert is_valid_period_key("monthly", "2026-12") is True
    assert is_valid_period_key("yearly", "2026") is True


@pytest.mark.parametrize(
    ("period_type", "key"),
    [
        ("yearly", "2026\n"),
        ("monthly", "2026-12\n"),
        ("weekly", "2026-W53\n"),
        ("yearly", "٢٠٢٦"),
        ("weekly", "9999-W52"),
    ],
)
def test_rejects_non_canonical_or_out_of_range_keys(period_type: PeriodType, key: str):
    assert is_valid_period_key(period_type, key) is False


def test_previous_period_key_before_year_one_raises_value_error():
    with pytest.raises(ValueError):
        previous_period_key("monthly", "0001-01")
