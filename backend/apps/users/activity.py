"""When each user was last here. Clans use it to find leaders who are gone."""

import logging

from django.core.cache import cache
from django.utils import timezone

from apps.users.models import User

logger = logging.getLogger(__name__)

TOUCH_INTERVAL = 3600  # seconds


def touch_last_active(user) -> None:
    """Note that the user is here, at most once an hour. Skipped while the cache is down."""
    try:
        is_due = cache.add(f"users:active:{user.pk}", 1, timeout=TOUCH_INTERVAL)
    except Exception:
        logger.warning("Skipped last_active_at: the cache is down", exc_info=True)
        return
    if is_due:
        User.objects.filter(pk=user.pk).update(last_active_at=timezone.now())
