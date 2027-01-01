"""Changing one's own progress. Every change locks the user's row first, so that two of them at
once (two tabs, or a list import beside a change by hand) happen one after the other."""

from django.contrib.auth import get_user_model
from django.db import transaction

from apps.tracker.models import UserProgress
from apps.tracker.selectors import get_series, highest_unit, unit_name
from common.errors import RuleViolation


def lock_progress_of(user) -> None:
    """no_key: inserts that only reference the user don't have to wait."""
    get_user_model().objects.select_for_update(no_key=True).get(pk=user.pk)


def set_progress(user, series_id: int, unit: int) -> UserProgress:
    """Save how far the user is. It may go down."""
    series = get_series(series_id)
    highest = highest_unit(series)
    if unit > highest:
        raise RuleViolation(
            "unit_too_high", f"The last {unit_name(series.kind)} is {highest}.", field="unit"
        )
    with transaction.atomic():
        lock_progress_of(user)
        progress, _ = UserProgress.objects.update_or_create(
            user=user,
            series=series,
            defaults={"unit": unit, "source": UserProgress.Source.SELF},
        )
    return progress


def delete_progress(user, series_id: int) -> None:
    series = get_series(series_id)
    with transaction.atomic():
        lock_progress_of(user)
        UserProgress.objects.filter(user=user, series=series).delete()
