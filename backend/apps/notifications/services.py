"""Telling people about things. Any app may call `notify`, so this module imports none of them."""

import logging
from collections.abc import Iterable
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.notifications.models import Notification

logger = logging.getLogger(__name__)

# A replaced notification turns unread again, but no more often than this.
REPLACE_UNREAD_AFTER = timedelta(days=1)


def notify(
    recipients: Iterable[int],
    kind: str,
    *,
    actor=None,
    clan=None,
    post=None,
    data: dict | None = None,
    dedupe_key: str = "",
    replace: bool = False,
) -> None:
    """Notify these users (by id) once the current transaction commits; nothing if it rolls back.

    With `replace`, one they already have with the same key is updated instead of kept as it is.
    Nobody is told about their own action. A failure is logged and never reaches the caller.
    `recipients` is read right away, so it may be a query about rows the caller then deletes.
    """
    user_ids = set(recipients) - {actor.pk if actor else None}
    if not user_ids:
        return
    fields = {
        "kind": kind,
        "actor_id": actor.pk if actor else None,
        "clan_id": clan.pk if clan else None,
        "post_id": post.pk if post else None,
        "data": data or {},
        "dedupe_key": dedupe_key,
    }
    transaction.on_commit(lambda: _deliver(user_ids, fields, replace))


def _deliver(user_ids: set[int], fields: dict, replace: bool) -> None:
    try:
        if replace:
            _update_existing(user_ids, fields)
        # Accounts can be deleted between the action and now.
        existing = get_user_model().objects.filter(pk__in=user_ids).values_list("pk", flat=True)
        rows = [Notification(recipient_id=pk, **fields) for pk in sorted(existing)]
        try:
            _insert(rows)
        except IntegrityError:
            # Something they refer to was deleted this very moment. One by one, so that a single
            # deleted recipient doesn't cost everyone else theirs.
            for row in rows:
                try:
                    _insert([row])
                except IntegrityError:
                    logger.info("Dropped a %s notification: its subject is gone", fields["kind"])
    except Exception:
        logger.exception("Could not create %s notifications", fields["kind"])


def _update_existing(user_ids: set[int], fields: dict) -> None:
    now = timezone.now()
    with transaction.atomic():
        same = Notification.objects.filter(
            recipient_id__in=user_ids, dedupe_key=fields["dedupe_key"]
        )
        same.filter(created_at__lt=now - REPLACE_UNREAD_AFTER).update(read_at=None, created_at=now)
        same.update(**fields)


def _insert(rows: list[Notification]) -> None:
    with transaction.atomic():
        Notification.objects.bulk_create(rows, ignore_conflicts=True)  # the dedupe key


def mark_read(user, ids: list[int] | None) -> None:
    """Mark these of the user's notifications as read, or all of them with None."""
    unread = Notification.objects.filter(recipient=user, read_at__isnull=True)
    if ids is not None:
        unread = unread.filter(pk__in=ids)
    unread.update(read_at=timezone.now())


def purge_old_notifications() -> int:
    cutoff = timezone.now() - timedelta(days=settings.NOTIFICATION_RETENTION_DAYS)
    return Notification.objects.filter(created_at__lt=cutoff).delete()[0]
