"""How old somebody is. People say it themselves; nothing here verifies it."""

from datetime import date

from django.conf import settings
from django.utils import timezone

OLDEST_AGE = 120  # an earlier date is a mistake


def utc_today() -> date:
    return timezone.now().date()


def age_on(born: date, today: date) -> int:
    """Full years. Somebody born on 29 February has their birthday on 1 March in other years."""
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def is_possible_birthday(born: date, today: date) -> bool:
    return born <= today and age_on(born, today) <= OLDEST_AGE


def is_old_enough(born: date, today: date) -> bool:
    return age_on(born, today) >= settings.MINIMUM_AGE
