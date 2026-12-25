"""Rules for linking art profiles and keeping `User.is_verified_artist` in step with them.

Every write locks the owner's row before touching their links. That keeps the link limit true
under parallel requests, and stops two removals from each believing the other link is still there.
"""

import secrets

from django.db import transaction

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
    return User.objects.select_for_update().get(pk=user_id)


def _set_verified_artist(user: User, verified: bool) -> None:
    """Update the flag, the trust level it feeds, and the cached profile. `user` must be locked."""
    User.objects.filter(pk=user.pk).update(is_verified_artist=verified)
    recompute_trust_levels(User.objects.filter(pk=user.pk))
    invalidate_profile_on_commit(user.username)


def _after_verified_link_removed(user: User) -> None:
    still_verified = ArtistLink.objects.filter(user=user, status=Status.VERIFIED).exists()
    _set_verified_artist(user, still_verified)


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
        link.delete()
        if link.status == Status.VERIFIED:
            _after_verified_link_removed(owner)
