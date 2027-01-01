"""What officers do with the posts in their clan. The posts stay their authors'.

Each service locks the clan first, then the post.
"""

from uuid import UUID

from django.db import transaction
from django.utils import timezone

from apps.clans import access
from apps.clans.events import record_event
from apps.clans.models import Clan, ClanEvent
from apps.posts.models import Post
from apps.posts.selectors import _visibility_q
from common.errors import RuleViolation

MAX_PINS = 3


def _lock_post(clan: Clan, public_id: UUID, actor) -> Post:
    post = (
        Post.objects.select_for_update(of=("self",))
        .select_related("author")
        .filter(_visibility_q(actor), clan=clan, public_id=public_id)
        .first()
    )
    if post is None:
        raise RuleViolation("post_not_found", "That post isn't in this clan.", status=404)
    if post.audience == Post.Audience.SEALED:
        # Pinning would show it, and taking it out of the clan would decide the war.
        raise RuleViolation(
            "post_in_war", "That drawing is in a clan war until the results are out.", status=409
        )
    return post


def _record(clan: Clan, kind: str, post: Post, actor) -> None:
    # Not the title: a members-only post taken out of the clan is its author's business again.
    # Not the author of a vault post either: officers who are behind read the log too.
    target = post.author if post.vault_id is None else None
    record_event(clan, kind, actor=actor, target=target, details={"post": str(post.public_id)})


def _make_room_for_pin(clan: Clan, actor) -> None:
    """Refuse a pin beyond the limit, unless one of the others is hidden from the officer.

    That happens when its author made their account private. The officer can't pick it to unpin,
    so the oldest such pin gives way.
    """
    pinned = Post.objects.filter(clan=clan, clan_pinned_at__isnull=False)
    pins = list(pinned.select_related("author").order_by("clan_pinned_at", "pk"))
    if len(pins) < MAX_PINS:
        return
    seen = set(pinned.filter(_visibility_q(actor)).values_list("pk", flat=True))
    hidden = next((post for post in pins if post.pk not in seen), None)
    if hidden is None:
        raise RuleViolation(
            "too_many_pins", f"A clan can pin {MAX_PINS} posts. Unpin one first.", status=409
        )
    _unpin(clan, hidden, actor)


def _unpin(clan: Clan, post: Post, actor) -> None:
    Post.objects.filter(pk=post.pk).update(clan_pinned_at=None)
    _record(clan, ClanEvent.Kind.POST_UNPINNED, post, actor)


def pin_post(actor, slug: str, public_id: UUID) -> None:
    with transaction.atomic():
        clan, _ = access.lock_clan_to_manage(slug, actor, "moderate_content")
        post = _lock_post(clan, public_id, actor)
        if post.vault_id is not None:
            raise RuleViolation("vault_post_not_pinnable", "Posts in a vault can't be pinned.")
        if post.clan_pinned_at is not None:
            return
        _make_room_for_pin(clan, actor)
        Post.objects.filter(pk=post.pk).update(clan_pinned_at=timezone.now())
        _record(clan, ClanEvent.Kind.POST_PINNED, post, actor)


def unpin_post(actor, slug: str, public_id: UUID) -> None:
    with transaction.atomic():
        clan, _ = access.lock_clan_to_manage(slug, actor, "moderate_content")
        post = _lock_post(clan, public_id, actor)
        if post.clan_pinned_at is None:
            return
        _unpin(clan, post, actor)


def remove_post(actor, slug: str, public_id: UUID) -> None:
    """Take a post out of the clan without deleting it.

    The audience stays as it is, so a members-only post is its author's alone from now on.
    Removing one must never make it public. It leaves its vault too.
    """
    with transaction.atomic():
        clan, _ = access.lock_clan_to_manage(slug, actor, "moderate_content")
        post = _lock_post(clan, public_id, actor)
        Post.objects.filter(pk=post.pk).update(
            clan=None, clan_pinned_at=None, vault=None, unlock_unit=None
        )
        _record(clan, ClanEvent.Kind.POST_REMOVED, post, actor)
