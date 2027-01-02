"""Whom somebody can't see. The only copy of this rule: every app that shows people, or what they
made, to a viewer asks here.

Blocking works both ways: neither of the two sees the other, whoever did it. Shared caches never
hold anything of this. Filter what was read from them, for each viewer.
"""

from django.db.models import Q, QuerySet

from apps.users.models import Block, User


def _is_signed_in(viewer) -> bool:
    return viewer is not None and viewer.is_authenticated


def not_hidden_q(viewer, field: str) -> Q:
    """Keeps the rows whose `field`, a link to a user, is somebody the viewer may see.

    It adds no query of its own. Rows without a user are kept.
    """
    if not _is_signed_in(viewer):
        return Q()
    blocked = Block.objects.filter(blocker=viewer).values("blocked_id")
    blocked_by = Block.objects.filter(blocked=viewer).values("blocker_id")
    return Q(**{f"{field}__isnull": True}) | ~(
        Q(**{f"{field}__in": blocked}) | Q(**{f"{field}__in": blocked_by})
    )


def hidden_user_ids(viewer) -> set[int]:
    """Everybody the viewer can't see, for filtering what came from a shared cache. One query."""
    if not _is_signed_in(viewer):
        return set()
    pairs = Block.objects.filter(Q(blocker=viewer) | Q(blocked=viewer)).values_list(
        "blocker_id", "blocked_id"
    )
    return {user_id for pair in pairs for user_id in pair} - {viewer.pk}


def is_hidden(viewer, user_id: int) -> bool:
    return user_id in hidden_user_ids(viewer)


def users_not_hidden_from(user_ids, other_id: int) -> set[int]:
    """Those of `user_ids` with no block between them and the other person. One query."""
    user_ids = set(user_ids)
    pairs = Block.objects.filter(
        Q(blocker=other_id, blocked__in=user_ids) | Q(blocked=other_id, blocker__in=user_ids)
    ).values_list("blocker_id", "blocked_id")
    return user_ids - {user_id for pair in pairs for user_id in pair}


def blocked_by(viewer) -> QuerySet[User]:
    """The people the viewer blocked. Never the other way round: nobody is told."""
    return User.objects.filter(blocks_received__blocker=viewer)
