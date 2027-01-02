"""Following people, and asking to follow those with a private account.

Everything here locks the two people first (block_services.lock_pair), so that a request, its
answer, a block and the switch between private and public can't cross.
"""

from django.db import transaction

from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.users.block_services import lock_pair, user_not_found
from apps.users.models import Follow, FollowRequest, User
from apps.users.selectors import user_by_username
from apps.users.visibility import is_hidden
from common.errors import RuleViolation


def _person(username: str, *, seen_by: User) -> User:
    user = user_by_username(username)
    if user is None or is_hidden(seen_by, user.pk):
        raise user_not_found()
    return user


def follow(follower: User, username: str) -> None:
    """Follow somebody, or ask to if their account is private. Doing it twice is fine."""
    target = _person(username, seen_by=follower)
    if target.pk == follower.pk:
        raise RuleViolation("invalid", "Cannot follow yourself.")
    with transaction.atomic():
        target = lock_pair(follower, target)[target.pk]
        if is_hidden(follower, target.pk):
            raise user_not_found()
        if Follow.objects.filter(follower=follower, following=target).exists():
            return
        if target.is_private:
            _ask_to_follow(follower, target)
            return
        Follow.objects.create(follower=follower, following=target)
        # The key outlives the follow, so following again later doesn't notify again.
        notify(
            [target.pk],
            Notification.Kind.FOLLOW,
            actor=follower,
            dedupe_key=f"follow:{follower.pk}",
        )


def _ask_to_follow(sender: User, target: User) -> None:
    _, is_new = FollowRequest.objects.get_or_create(sender=sender, target=target)
    if is_new:
        notify(
            [target.pk],
            Notification.Kind.FOLLOW_REQUEST,
            actor=sender,
            # One per sender. Withdrawing and asking again brings it back at most once a day.
            dedupe_key=f"follow_request:{sender.pk}",
            replace=True,
        )


def unfollow(follower: User, username: str) -> None:
    """Stop following somebody, or withdraw the request to."""
    target = _person(username, seen_by=follower)
    with transaction.atomic():
        lock_pair(follower, target)
        Follow.objects.filter(follower=follower, following=target).delete()
        FollowRequest.objects.filter(sender=follower, target=target).delete()


def answer_follow_request(target: User, username: str, *, accept: bool) -> None:
    """404 once the request is gone: withdrawn, or answered in another tab."""
    sender = _person(username, seen_by=target)
    with transaction.atomic():
        lock_pair(sender, target)
        deleted, _ = FollowRequest.objects.filter(sender=sender, target=target).delete()
        if not deleted:
            raise RuleViolation(
                "follow_request_not_found", "This request is no longer open.", status=404
            )
        if accept:
            Follow.objects.get_or_create(follower=sender, following=target)


def remove_follower(target: User, username: str) -> None:
    """They aren't told. Twice is fine."""
    follower = _person(username, seen_by=target)
    Follow.objects.filter(follower=follower, following=target).delete()


def accept_waiting_requests(target: User) -> None:
    """For somebody going public, whose row the caller has changed in this transaction. A request
    at the same moment is either here already or finds the account public."""
    waiting = FollowRequest.objects.filter(target=target)
    Follow.objects.bulk_create(
        [Follow(follower_id=request.sender_id, following=target) for request in waiting],
        ignore_conflicts=True,
    )
    waiting.delete()
