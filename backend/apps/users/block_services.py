"""Blocking somebody, and undoing it. What a block hides is decided in visibility.py."""

from django.db import transaction
from django.db.models import Q

from apps.users.models import Block, Follow, FollowRequest, User
from apps.users.selectors import user_by_username
from apps.users.visibility import is_hidden
from common.errors import RuleViolation


def user_not_found() -> RuleViolation:
    """Also the answer about somebody who is hidden, so that nobody learns of a block."""
    return RuleViolation("not_found", "User not found.", status=404)


def lock_pair(one: User, other: User) -> dict[int, User]:
    """The two as they are now, by id. Following and blocking take this lock, so that neither
    slips in beside the other."""
    users = User.objects.select_for_update(no_key=True).filter(pk__in=[one.pk, other.pk])
    found = {user.pk: user for user in users.order_by("pk")}
    if len(found) < 2:
        raise user_not_found()  # deleted this very moment
    return found


def block_user(blocker: User, username: str) -> None:
    """Hide the two from each other and end their follows, which unblocking doesn't bring back."""
    target = user_by_username(username)
    if target is None:
        raise user_not_found()
    if target.pk == blocker.pk:
        raise RuleViolation("invalid", "You can't block yourself.")
    with transaction.atomic():
        lock_pair(blocker, target)
        if Block.objects.filter(blocker=blocker, blocked=target).exists():
            return
        if is_hidden(blocker, target.pk):
            raise user_not_found()  # they blocked first
        Block.objects.create(blocker=blocker, blocked=target)
        Follow.objects.filter(
            Q(follower=blocker, following=target) | Q(follower=target, following=blocker)
        ).delete()
        FollowRequest.objects.filter(
            Q(sender=blocker, target=target) | Q(sender=target, target=blocker)
        ).delete()


def unblock_user(blocker: User, username: str) -> None:
    """Doing it twice is fine."""
    target = user_by_username(username)
    if target is None:
        raise user_not_found()
    deleted, _ = Block.objects.filter(blocker=blocker, blocked=target).delete()
    if not deleted and is_hidden(blocker, target.pk):
        raise user_not_found()
