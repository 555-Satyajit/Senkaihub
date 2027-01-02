"""Whom somebody can't see. The only copy of this rule: every app that shows people, or what they
made, to a viewer asks here.

- Blocking works both ways: neither of the two sees the other, whoever did it.
- An account that waits to be erased is hidden from everybody, signed out or not.

Shared caches never hold anything of this. Filter what was read from them, for each viewer.
"""

from collections.abc import Iterable

from django.db.models import Q, QuerySet

from apps.users.models import Block, User


def _is_signed_in(viewer) -> bool:
    return viewer is not None and viewer.is_authenticated


def not_hidden_q(viewer, field: str = "") -> Q:
    """Keeps the rows whose `field`, a link to a user, is somebody the viewer may see. Without a
    field the rows are the users themselves.

    It adds no query of its own. Rows without a user are kept.
    """
    path = f"{field}__" if field else ""
    visible = Q(**{f"{path}deletion_requested_at__isnull": True})
    if not _is_signed_in(viewer):
        return visible
    user_id = field or "pk"
    blocked = Block.objects.filter(blocker=viewer).values("blocked_id")
    blocked_by = Block.objects.filter(blocked=viewer).values("blocker_id")
    not_blocked = ~(Q(**{f"{user_id}__in": blocked}) | Q(**{f"{user_id}__in": blocked_by}))
    return visible & (Q(**{f"{user_id}__isnull": True}) | not_blocked)


def hidden_among(viewer, user_ids: Iterable[int | None]) -> set[int]:
    """Those of `user_ids` the viewer can't see, for what came from a shared cache. One query."""
    user_ids = {user_id for user_id in user_ids if user_id is not None}
    if not user_ids:
        return set()
    users = User.objects.filter(pk__in=user_ids).exclude(not_hidden_q(viewer))
    return set(users.values_list("pk", flat=True))


def is_hidden(viewer, user_id: int) -> bool:
    return bool(hidden_among(viewer, [user_id]))


def users_not_hidden_from(user_ids: Iterable[int], other_id: int) -> set[int]:
    """Those of `user_ids` with no block between them and the other person. One query."""
    user_ids = set(user_ids)
    pairs = Block.objects.filter(
        Q(blocker=other_id, blocked__in=user_ids) | Q(blocked=other_id, blocker__in=user_ids)
    ).values_list("blocker_id", "blocked_id")
    return user_ids - {user_id for pair in pairs for user_id in pair}


def blocked_by(viewer) -> QuerySet[User]:
    """The people the viewer blocked. Never the other way round: nobody is told."""
    return User.objects.filter(blocks_received__blocker=viewer, deletion_requested_at__isnull=True)
