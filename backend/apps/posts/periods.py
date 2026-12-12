"""Pure UTC calendar period helpers for The Apex (Hall of Fame & Category of the Week)."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

PeriodType = Literal["weekly", "monthly", "yearly"]


def _to_utc(moment: datetime) -> datetime:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("moment must be timezone-aware")
    return moment.astimezone(UTC)


def _format_weekly(utc_dt: datetime) -> str:
    iso = utc_dt.date().isocalendar()
    return f"{iso.year:04d}-W{iso.week:02d}"


def _format_monthly(utc_dt: datetime) -> str:
    return f"{utc_dt.year:04d}-{utc_dt.month:02d}"


def _format_yearly(utc_dt: datetime) -> str:
    return f"{utc_dt.year:04d}"


def _weekly_bounds(match: re.Match[str], period_key: str) -> tuple[datetime, datetime]:
    year, week = int(match.group(1)), int(match.group(2))
    start_date = date.fromisocalendar(year, week, 1)
    start = datetime(start_date.year, start_date.month, start_date.day, tzinfo=UTC)
    try:
        return start, start + timedelta(days=7)
    except OverflowError as exc:
        raise ValueError(f"Weekly period out of range: {period_key!r}") from exc


def _monthly_bounds(match: re.Match[str], _period_key: str) -> tuple[datetime, datetime]:
    year, month = int(match.group(1)), int(match.group(2))
    start = datetime(year, month, 1, tzinfo=UTC)
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
    return start, datetime(next_year, next_month, 1, tzinfo=UTC)


def _yearly_bounds(match: re.Match[str], _period_key: str) -> tuple[datetime, datetime]:
    year = int(match.group(1))
    return datetime(year, 1, 1, tzinfo=UTC), datetime(year + 1, 1, 1, tzinfo=UTC)


def _weekly_start(utc_dt: datetime) -> datetime:
    monday = utc_dt.date() - timedelta(days=utc_dt.weekday())
    return datetime(monday.year, monday.month, monday.day, tzinfo=UTC)


def _monthly_start(utc_dt: datetime) -> datetime:
    return datetime(utc_dt.year, utc_dt.month, 1, tzinfo=UTC)


def _yearly_start(utc_dt: datetime) -> datetime:
    return datetime(utc_dt.year, 1, 1, tzinfo=UTC)


@dataclass(frozen=True)
class _PeriodSpec:
    pattern: re.Pattern[str]
    format_key: Callable[[datetime], str]
    parse_bounds: Callable[[re.Match[str], str], tuple[datetime, datetime]]
    current_start: Callable[[datetime], datetime]


_PERIOD_SPECS: dict[PeriodType, _PeriodSpec] = {
    "weekly": _PeriodSpec(
        pattern=re.compile(r"([0-9]{4})-W(0[1-9]|[1-4][0-9]|5[0-3])\Z"),
        format_key=_format_weekly,
        parse_bounds=_weekly_bounds,
        current_start=_weekly_start,
    ),
    "monthly": _PeriodSpec(
        pattern=re.compile(r"([0-9]{4})-(0[1-9]|1[0-2])\Z"),
        format_key=_format_monthly,
        parse_bounds=_monthly_bounds,
        current_start=_monthly_start,
    ),
    "yearly": _PeriodSpec(
        pattern=re.compile(r"([0-9]{4})\Z"),
        format_key=_format_yearly,
        parse_bounds=_yearly_bounds,
        current_start=_yearly_start,
    ),
}


def _get_spec(period_type: PeriodType) -> _PeriodSpec:
    spec = _PERIOD_SPECS.get(period_type)
    if spec is None:
        raise ValueError(f"Unsupported period_type: {period_type!r}")
    return spec


def _step_back_key(spec: _PeriodSpec, start: datetime, label: str) -> str:
    try:
        return spec.format_key(start - timedelta(days=1))
    except OverflowError as exc:
        raise ValueError(f"No period before {label}") from exc


def period_key_for(period_type: PeriodType, moment: datetime) -> str:
    """Return the UTC period key for an aware datetime."""
    spec = _get_spec(period_type)
    return spec.format_key(_to_utc(moment))


def period_bounds(period_type: PeriodType, period_key: str) -> tuple[datetime, datetime]:
    """Return aware UTC [start, end) bounds for a period key."""
    spec = _get_spec(period_type)
    match = spec.pattern.match(period_key)
    if not match:
        raise ValueError(f"Invalid {period_type} period key: {period_key!r}")
    return spec.parse_bounds(match, period_key)


def previous_period_key(period_type: PeriodType, period_key: str) -> str:
    """Return the period key immediately preceding `period_key`."""
    spec = _get_spec(period_type)
    start, _ = period_bounds(period_type, period_key)
    return _step_back_key(spec, start, repr(period_key))


def latest_closed_period_key(period_type: PeriodType, now: datetime) -> str:
    """Return the most recent period that ended at or before `now`."""
    spec = _get_spec(period_type)
    start = spec.current_start(_to_utc(now))
    return _step_back_key(spec, start, now.isoformat())


def is_valid_period_key(period_type: PeriodType, period_key: str) -> bool:
    """Return True iff `period_key` is valid for `period_type`."""
    try:
        period_bounds(period_type, period_key)
    except ValueError:
        return False
    return True
