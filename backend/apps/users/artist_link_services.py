"""Rules for linking art profiles and keeping `User.is_verified_artist` in step with them.

Every write locks the owner's row before touching their links. That keeps the link limit true
under parallel requests, and stops two removals from each believing the other link is still there.
The lock is `no_key` because `verified_by` makes Postgres take a key-share lock on the approving
admin's row: with a full lock, two admins approving each other's links would deadlock.
"""

import secrets

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.users.artist_links import parse_profile_url
from apps.users.models import ArtistLink, User
from apps.users.services import invalidate_profile_on_commit, recompute_trust_levels
from common.errors import RuleViolation

MAX_ARTIST_LINKS = 5
# No 0/o or 1/l/i: people may retype the code into a bio.
CODE_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"

Status = ArtistLink.Status


def _new_verification_code() -> str:
    return "senkai-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))


def _not_found() -> RuleViolation:
    return RuleViolation("not_found", "Link not found.", status=404)


def _handle_taken() -> RuleViolation:
    return RuleViolation(
        "handle_already_verified",
        "This profile is already verified for another user.",
        status=409,
    )


def _verified_for_someone_else(user_id: int, platform: str, handle: str) -> bool:
    return (
        ArtistLink.objects.filter(platform=platform, handle=handle, status=Status.VERIFIED)
        .exclude(user_id=user_id)
        .exists()
    )


def _lock_user(user_id: int) -> User:
    return User.objects.select_for_update(no_key=True).get(pk=user_id)


def _set_verified_artist(user: User, verified: bool) -> None:
    """Update the flag, the trust level it feeds, and the cached profile. `user` must be locked."""
    User.objects.filter(pk=user.pk).update(is_verified_artist=verified)
    recompute_trust_levels(User.objects.filter(pk=user.pk))
    invalidate_profile_on_commit(user.username)


def _after_verified_link_removed(user: User) -> None:
    still_verified = ArtistLink.objects.filter(user=user, status=Status.VERIFIED).exists()
    _set_verified_artist(user, still_verified)


def _delete(owner: User, link: ArtistLink) -> None:
    link.delete()
    if link.status == Status.VERIFIED:
        _after_verified_link_removed(owner)


def add_artist_link(user: User, profile_url: str) -> ArtistLink:
    parsed = parse_profile_url(profile_url)
    with transaction.atomic():
        _lock_user(user.pk)
        links = list(ArtistLink.objects.filter(user=user))
        if any(
            (link.platform, link.handle) == (parsed.platform, parsed.handle)
            and link.status != Status.REJECTED
            for link in links
        ):
            raise RuleViolation("already_linked", "You already added this profile.", status=409)
        if len(links) >= MAX_ARTIST_LINKS:
            raise RuleViolation(
                "too_many_links",
                f"You can add up to {MAX_ARTIST_LINKS} art profiles. Remove one first.",
                status=409,
            )
        if _verified_for_someone_else(user.pk, parsed.platform, parsed.handle):
            raise _handle_taken()
        return ArtistLink.objects.create(
            user=user, verification_code=_new_verification_code(), **parsed._asdict()
        )


def delete_own_link(user: User, link_id: int) -> None:
    """Delete one of `user`'s links. Someone else's link looks the same as a missing one."""
    with transaction.atomic():
        owner = _lock_user(user.pk)
        link = ArtistLink.objects.select_for_update().filter(pk=link_id, user=owner).first()
        if link is None:
            raise _not_found()
        _delete(owner, link)


def _lock_link(link_id: int) -> tuple[User, ArtistLink]:
    """Lock a link's owner, then the link, for an admin decision."""
    user_id = ArtistLink.objects.filter(pk=link_id).values_list("user_id", flat=True).first()
    if user_id is None:
        raise _not_found()
    owner = User.objects.select_for_update(no_key=True).filter(pk=user_id).first()
    link = ArtistLink.objects.select_for_update().filter(pk=link_id).first()
    if owner is None or link is None:  # deleted while we waited for the lock
        raise _not_found()
    return owner, link


def approve_link(link_id: int, *, by: User) -> ArtistLink:
    """Verify a pending link and make its owner a verified artist."""
    with transaction.atomic():
        owner, link = _lock_link(link_id)
        if link.status != Status.PENDING:
            raise RuleViolation(
                "link_not_pending", "Only pending links can be approved.", status=409
            )
        link.status = Status.VERIFIED
        link.verified_by = by
        link.verified_at = timezone.now()
        try:
            # The unique constraint decides when two users' claims are approved at once.
            with transaction.atomic():
                link.save(update_fields=["status", "verified_by", "verified_at"])
        except IntegrityError:
            raise _handle_taken() from None
        _set_verified_artist(owner, True)
    return link


def reject_link(link_id: int) -> ArtistLink:
    """Reject a pending link, or take back the approval of a verified one."""
    with transaction.atomic():
        owner, link = _lock_link(link_id)
        if link.status == Status.REJECTED:
            raise RuleViolation(
                "link_already_rejected", "This link is already rejected.", status=409
            )
        was_verified = link.status == Status.VERIFIED
        link.status = Status.REJECTED
        link.verified_by = None
        link.verified_at = None
        link.save(update_fields=["status", "verified_by", "verified_at"])
        if was_verified:
            _after_verified_link_removed(owner)
    return link


def delete_link(link_id: int) -> None:
    """Delete any user's link (admin only)."""
    with transaction.atomic():
        owner, link = _lock_link(link_id)
        _delete(owner, link)
