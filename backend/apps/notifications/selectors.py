"""What a person sees in their notifications."""

from datetime import datetime

from django.db.models import Q, QuerySet

from apps.clans.models import Clan, ClanMembership
from apps.notifications.groups import ABOUT_OWN_CLAN
from apps.notifications.models import Notification
from apps.posts.models import Post
from apps.posts.selectors import _visibility_q
from apps.users.visibility import hidden_among, not_hidden_q
from common.cursors import decode_time_cursor, encode_cursor


def visible_notifications(user) -> QuerySet[Notification]:
    """The user's notifications, without those about a post they can no longer see, or about what
    somebody did who is hidden from them by now."""
    posts = Post.objects.filter(_visibility_q(user))
    return Notification.objects.filter(
        Q(post__isnull=True) | Q(post__in=posts),
        Q(kind__in=ABOUT_OWN_CLAN) | not_hidden_q(user, "actor"),
        recipient=user,
    )


def unread_count(user) -> int:
    return visible_notifications(user).filter(read_at__isnull=True).count()


def _own_clan_id(user) -> int | None:
    return ClanMembership.objects.filter(user=user).values_list("clan_id", flat=True).first()


def _clan_out(clan: Clan | None, own_clan_id: int | None) -> dict | None:
    """None for a clan an admin has hidden. No slug when there is no page left to open."""
    if clan is None or (clan.status == Clan.Status.SUSPENDED and clan.pk != own_clan_id):
        return None
    return {
        "slug": None if clan.status == Clan.Status.DISBANDED else clan.slug,
        "name": clan.name,
        "tag": clan.tag,
        "crest_url": clan.crest_url,
    }


def _notification_out(
    notification: Notification, own_clan_id: int | None, hidden: set[int]
) -> dict:
    actor, post, data = notification.actor, notification.post, notification.data
    if notification.actor_id in hidden:
        actor = None
    return {
        "id": notification.pk,
        "kind": notification.kind,
        "actor": actor
        and {
            "username": actor.username,
            "display_name": actor.display_name,
            "avatar_url": actor.avatar_url,
        },
        "clan": _clan_out(notification.clan, own_clan_id),
        "post": post and {"public_id": post.public_id, "title": post.title},
        "role": data.get("role"),
        "invite_code": data.get("invite_code"),
        "is_new_leader": data.get("leader_id") == notification.recipient_id,
        "has_bye": data.get("has_bye", False),
        "war_outcome": data.get("outcome"),
        "about": data.get("about"),
        "is_upheld": data.get("is_upheld"),
        "reason": data.get("reason"),
        "is_read": notification.read_at is not None,
        "created_at": notification.created_at,
    }


def list_notifications(
    user, *, cursor: str | None, unread: bool, clans: bool, limit: int = 20
) -> dict:
    """Newest first. `clans` keeps only those about clans."""
    found = visible_notifications(user)
    if unread:
        found = found.filter(read_at__isnull=True)
    if clans:
        found = found.filter(clan__isnull=False)
    if cursor:
        created_at, row_id = decode_time_cursor(cursor, "notifications")
        found = found.filter(Q(created_at__lt=created_at) | Q(created_at=created_at, pk__lt=row_id))
    rows = list(
        found.select_related("actor", "clan", "post").order_by("-created_at", "-pk")[: limit + 1]
    )
    page = rows[:limit]
    own_clan_id, hidden = _own_clan_id(user), hidden_among(user, (row.actor_id for row in page))
    return {
        "items": [_notification_out(row, own_clan_id, hidden) for row in page],
        "next_cursor": encode_cursor("notifications", page[-1].created_at, page[-1].pk)
        if len(rows) > limit
        else None,
    }


def get_notification(user, notification_id: int) -> dict:
    """One notification as the list shows it. Raises DoesNotExist if the list wouldn't."""
    found = visible_notifications(user).select_related("actor", "clan", "post")
    row = found.get(pk=notification_id)
    return _notification_out(row, _own_clan_id(user), hidden_among(user, [row.actor_id]))


def unread_notification(user, notification_id: int, *, since: datetime) -> dict | None:
    """One notification as the list shows it. None once it is read, hidden or older than that."""
    found = visible_notifications(user).filter(
        pk=notification_id, read_at__isnull=True, created_at__gte=since
    )
    row = found.select_related("actor", "clan", "post").first()
    return row and _notification_out(row, _own_clan_id(user), hidden_among(user, [row.actor_id]))
