"""When wars happen. Pure functions of the settings and a moment in time.

Time is cut into slots of one war each, counted from a Monday at 00:00 UTC. With the default
lengths a slot is a week. Shorter ones let a whole war run in minutes, for tests and local use.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from django.conf import settings

FIRST_MONDAY = datetime(1970, 1, 5, tzinfo=UTC)


@dataclass(frozen=True)
class Slot:
    starts_at: datetime
    registration_closes_at: datetime
    submissions_close_at: datetime
    voting_closes_at: datetime
    results_at: datetime


def slot_length() -> timedelta:
    return sum(_phases(), timedelta())


def _phases() -> tuple[timedelta, ...]:
    minutes = (
        settings.WAR_REGISTRATION_MINUTES,
        settings.WAR_SUBMISSION_MINUTES,
        settings.WAR_VOTING_MINUTES,
        settings.WAR_REVIEW_MINUTES,
    )
    return tuple(timedelta(minutes=value) for value in minutes)


def slot_at(now: datetime) -> Slot:
    """The slot that `now` falls in."""
    length = slot_length()
    times = [FIRST_MONDAY + (now - FIRST_MONDAY) // length * length]
    for phase in _phases():
        times.append(times[-1] + phase)
    return Slot(*times)


def season_length() -> timedelta:
    return slot_length() * settings.WAR_SEASON_WARS


def next_opening(now: datetime) -> datetime:
    return slot_at(now).results_at
