"""Pure UTC calendar period helpers for The Apex (Hall of Fame & Category of the Week)."""

import re
from datetime import UTC, date, datetime, timedelta
from typing import Literal

PeriodType = Literal["weekly", "monthly", "yearly"]

_WEEKLY_RE = re.compile(r"^(\d{4})-W(0[1-9]|[1-4]\d|5[0-3])$")
_MONTHLY_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_YEARLY_RE = re.compile(r"^(\d{4})$")


def _to_utc(moment: datetime) -> datetime:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("moment must be timezone-aware")
    return moment.astimezone(UTC)


def period_key_for(period_type: PeriodType, moment: datetime) -> str:
    """Return the UTC period key for an aware datetime."""
    utc_dt = _to_utc(moment)
    if period_type == "weekly":
        iso = utc_dt.date().isocalendar()
        return f"{iso.year:04d}-W{iso.week:02d}"
    if period_type == "monthly":
        return f"{utc_dt.year:04d}-{utc_dt.month:02d}"
    if period_type == "yearly":
        return f"{utc_dt.year:04d}"
    raise ValueError(f"Unsupported period_type: {period_type!r}")


def period_bounds(period_type: PeriodType, period_key: str) -> tuple[datetime, datetime]:
    """Return aware UTC [start, end) bounds for a period key."""
    if period_type == "weekly":
        match = _WEEKLY_RE.match(period_key)
        if not match:
            raise ValueError(f"Invalid weekly period key: {period_key!r}")
        year, week = int(match.group(1)), int(match.group(2))
        start_date = date.fromisocalendar(year, week, 1)
        start = datetime(start_date.year, start_date.month, start_date.day, tzinfo=UTC)
        return start, start + timedelta(days=7)

    if period_type == "monthly":
        match = _MONTHLY_RE.match(period_key)
        if not match:
            raise ValueError(f"Invalid monthly period key: {period_key!r}")
        year, month = int(match.group(1)), int(match.group(2))
        start = datetime(year, month, 1, tzinfo=UTC)
        next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
        return start, datetime(next_year, next_month, 1, tzinfo=UTC)

    if period_type == "yearly":
        match = _YEARLY_RE.match(period_key)
        if not match:
            raise ValueError(f"Invalid yearly period key: {period_key!r}")
        year = int(match.group(1))
        return datetime(year, 1, 1, tzinfo=UTC), datetime(year + 1, 1, 1, tzinfo=UTC)

    raise ValueError(f"Unsupported period_type: {period_type!r}")


def previous_period_key(period_type: PeriodType, period_key: str) -> str:
    """Return the period key immediately preceding `period_key`."""
    start, _ = period_bounds(period_type, period_key)
    return period_key_for(period_type, start - timedelta(days=1))


def latest_closed_period_key(period_type: PeriodType, now: datetime) -> str:
    """Return the most recent period that ended at or before `now`."""
    return previous_period_key(period_type, period_key_for(period_type, now))


def is_valid_period_key(period_type: PeriodType, period_key: str) -> bool:
    """Return True iff `period_key` is valid for `period_type`."""
    try:
        period_bounds(period_type, period_key)
    except ValueError:
        return False
    return True
