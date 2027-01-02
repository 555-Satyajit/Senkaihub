"""Telling people about things. Any app may call `notify`, so this module imports none of them,
except for the rule about who is hidden from whom."""

import logging
from collections.abc import Iterable
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.notifications.groups import is_about_own_clan
from apps.notifications.models import Notification
from apps.notifications.preferences import without_turned_off
from apps.notifications.push_devices import is_push_on
from apps.realtime.publisher import publish, user_channel
from apps.users.visibility import users_not_hidden_from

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
    Nobody is told about their own action, about what they turned off in their settings, or about
    what somebody did who is hidden from them (but see groups.is_about_own_clan).
    A failure is logged and never reaches the caller.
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
        user_ids = without_turned_off(user_ids, fields["kind"])
        if fields["actor_id"] is not None and not is_about_own_clan(fields["kind"]):
            user_ids = users_not_hidden_from(user_ids, fields["actor_id"])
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
        # Locked, so that of two replacements at once only one finds it old.
        old = same.filter(created_at__lt=now - REPLACE_UNREAD_AFTER).select_for_update()
        unread_again = list(old.order_by("pk"))
        same.filter(pk__in=[row.pk for row in unread_again]).update(read_at=None, created_at=now)
        same.update(**fields)
        _announce(unread_again, fields["kind"])


def _insert(rows: list[Notification]) -> None:
    if not rows:
        return
    kind = rows[0].kind
    with transaction.atomic():
        if rows[0].dedupe_key:
            Notification.objects.bulk_create(rows, ignore_conflicts=True)
            rows = _really_inserted(rows)
        else:
            Notification.objects.bulk_create(rows)
        _announce(rows, kind)


def _really_inserted(rows: list[Notification]) -> list[Notification]:
    """Those the dedupe key didn't drop, with their ids, which ignore_conflicts doesn't return.

    Ours have exactly the creation time that bulk_create gave them.
    """
    created_at = {row.recipient_id: row.created_at for row in rows}
    saved = Notification.objects.filter(
        recipient_id__in=created_at, dedupe_key=rows[0].dedupe_key
    ).only("id", "recipient_id", "created_at")
    return [row for row in saved if row.created_at == created_at[row.recipient_id]]


def _announce(rows: list[Notification], kind: str) -> None:
    """Tell the recipients' open tabs, where the text stays behind the API, and their devices."""
    for row in rows:
        publish(
            user_channel(row.recipient_id), "notification.created", {"id": row.pk, "kind": kind}
        )
    ids = [row.pk for row in rows]
    if ids:
        transaction.on_commit(lambda: _queue_pushes(ids))


def _queue_pushes(notification_ids: list[int]) -> None:
    """Hand them to Celery. Without it the notifications are still there, only without popups."""
    from apps.notifications.tasks import send_pushes_task  # it imports this module

    try:
        if is_push_on():
            # With the default retries: without a broker this fails within a second, while
            # retry=False waits for six.
            send_pushes_task.delay(notification_ids)
    except Exception:
        logger.exception("Could not queue pushes for %s notification(s)", len(notification_ids))


def mark_read(user, ids: list[int] | None) -> None:
    """Mark these of the user's notifications as read, or all of them with None."""
    unread = Notification.objects.filter(recipient=user, read_at__isnull=True)
    if ids is not None:
        unread = unread.filter(pk__in=ids)
    unread.update(read_at=timezone.now())


def purge_old_notifications() -> int:
    cutoff = timezone.now() - timedelta(days=settings.NOTIFICATION_RETENTION_DAYS)
    return Notification.objects.filter(created_at__lt=cutoff).delete()[0]
