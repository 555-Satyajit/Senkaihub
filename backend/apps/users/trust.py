"""Trust levels (0-3), Discourse style. Rules elsewhere check `user.trust_level >= N`."""

from datetime import datetime, timedelta

from django.conf import settings


def compute_trust_level(
    *,
    onboarded_at: datetime | None,
    activity: int,
    is_verified_artist: bool,
    reports_upheld: int,
    reports_rejected: int,
    active_strikes: int = 0,
    now: datetime,
) -> int:
    """Pure trust level for one user. `activity` is their posts plus non-deleted comments."""
    age = now - onboarded_at if onboarded_at is not None else None
    if age is None or age < timedelta(days=settings.TRUST_TL1_MIN_DAYS) or activity == 0:
        level = 0
    else:
        level = 1
        if (
            age >= timedelta(days=settings.TRUST_TL2_MIN_DAYS)
            and activity >= settings.TRUST_TL2_MIN_ACTIVITY
            and reports_rejected <= max(settings.TRUST_TL2_MAX_REJECTED_REPORTS, reports_upheld)
        ):
            level = 2
        if is_verified_artist:
            level = 3
    return max(level - active_strikes, 0)
