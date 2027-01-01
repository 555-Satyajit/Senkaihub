"""When popups may appear on somebody's devices, and how much they say."""

from datetime import datetime, time, timedelta
from functools import cache
from zoneinfo import ZoneInfo, available_timezones

from django.utils import timezone

from apps.notifications.models import PopupSettings
from common.errors import RuleViolation

PAUSES = {"1h": timedelta(hours=1), "8h": timedelta(hours=8)}


def get_popup_settings(user) -> PopupSettings:
    """The user's row, or an unsaved one with the defaults."""
    return PopupSettings.objects.filter(user=user).first() or PopupSettings(user=user)


def popup_settings_out(popups: PopupSettings) -> dict:
    is_paused = _is_paused(popups, timezone.now())
    return {
        "pause": {"is_paused": is_paused, "until": popups.paused_until if is_paused else None},
        "quiet_hours": {
            "is_on": popups.has_quiet_hours,
            "start": f"{popups.quiet_start:%H:%M}",
            "end": f"{popups.quiet_end:%H:%M}",
            "time_zone": popups.time_zone,
        },
        "hide_details": popups.hides_details,
    }


def popup_changes(
    *,
    pause: str | None = None,
    quiet_hours: dict | None = None,
    hide_details: bool | None = None,
) -> dict:
    """The fields of PopupSettings these change. None leaves a setting as it is."""
    changes = {}
    if pause is not None:
        length = PAUSES.get(pause)
        changes["is_paused"] = pause != "off"
        changes["paused_until"] = timezone.now() + length if length else None
    if quiet_hours is not None:
        start, end = (time.fromisoformat(quiet_hours[key]) for key in ("start", "end"))
        if start == end:
            raise RuleViolation(
                "invalid_quiet_hours",
                "Quiet hours can't start and end at the same time.",
                field="quiet_hours.end",
            )
        if quiet_hours["time_zone"] not in _time_zones():
            raise RuleViolation(
                "invalid_time_zone", "We don't know this time zone.", field="quiet_hours.time_zone"
            )
        changes["has_quiet_hours"] = quiet_hours["is_on"]
        changes["quiet_start"], changes["quiet_end"] = start, end
        changes["time_zone"] = quiet_hours["time_zone"]
    if hide_details is not None:
        changes["hides_details"] = hide_details
    return changes


def are_popups_held_back(popups: PopupSettings, now: datetime) -> bool:
    return _is_paused(popups, now) or _is_quiet(popups, now)


def _is_paused(popups: PopupSettings, now: datetime) -> bool:
    return popups.is_paused and (popups.paused_until is None or now < popups.paused_until)


def _is_quiet(popups: PopupSettings, now: datetime) -> bool:
    """By the clock on the person's wall, so a daylight saving change needs no extra care."""
    if not popups.has_quiet_hours:
        return False
    clock = now.astimezone(ZoneInfo(popups.time_zone)).time()
    start, end = popups.quiet_start, popups.quiet_end
    if start < end:
        return start <= clock < end
    return clock >= start or clock < end  # past midnight


@cache
def _time_zones() -> set[str]:
    """Old names too: some browsers still say Asia/Calcutta."""
    return available_timezones()
