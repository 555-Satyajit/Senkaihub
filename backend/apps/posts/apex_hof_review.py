"""The Hall of Fame review window: publish provisional entries, or revoke and replace them."""

import logging
from collections.abc import Iterable
from datetime import datetime, timedelta
from functools import partial

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from common.errors import RuleViolation

from .apex_services import (
    AUTHOR_BANNED,
    AUTHOR_INACTIVE,
    acquire_hof_scope_lock,
    blocked_post_ids,
    compute_hall_of_fame,
    invalidate_hof_cache,
    is_unfinished,
    last_settled_rank,
    provisional_entry,
    rank_hall_of_fame,
)
from .apex_status import is_apex_banned
from .models import HallOfFameEntry, Post
from .periods import period_bounds

logger = logging.getLogger(__name__)

Status = HallOfFameEntry.Status
MAX_REVOKED_REASON = HallOfFameEntry._meta.get_field("revoked_reason").max_length


def _lock_scope(period_type: str, period_key: str, scope: str) -> list[HallOfFameEntry]:
    """Every entry of the scope in rank order, locked against compute and other reviews."""
    acquire_hof_scope_lock(period_type, period_key, scope)
    return list(
        HallOfFameEntry.objects.select_for_update()
        .filter(period_type=period_type, period_key=period_key, scope=scope)
        .order_by("rank", "pk")
    )


def _revoke_and_refill(
    entries: list[HallOfFameEntry], reasons: dict[int, str], now: datetime
) -> None:
    """Revoke entries (pk -> reason) of a locked scope and close the gaps they leave.

    Provisional entries below the last published rank move up, and the next candidates take the
    ranks that frees, as new provisional entries. Published and manual entries never move.
    """
    revoked = [entry for entry in entries if entry.pk in reasons]
    for entry in revoked:
        entry.status = Status.REVOKED
        entry.revoked_reason = reasons[entry.pk][:MAX_REVOKED_REASON]
        entry.save(update_fields=["status", "revoked_reason"])

    live = [entry for entry in entries if entry.status != Status.REVOKED]
    settled = last_settled_rank(live)
    movable = [e for e in live if e.status == Status.PROVISIONAL and e.rank > settled]
    fixed_ranks = {entry.rank for entry in live if entry not in movable}
    top_n = settings.APEX_HOF_TOP_N
    free_ranks = [r for r in range(settled + 1, top_n + 1) if r not in fixed_ranks]

    # One row at a time, best rank first: each moves into a rank that is already free. Postgres
    # checks uq_hof_slot per row, so a single UPDATE of all of them could collide.
    for rank, entry in zip(free_ranks, movable, strict=False):
        if entry.rank != rank:
            entry.rank = rank
            entry.save(update_fields=["rank"])

    # Only as many newcomers as places lost, so a quiet period isn't topped up later.
    lost = sum(entry.rank > settled for entry in revoked)
    open_ranks = free_ranks[len(movable) :][:lost]
    if not open_ranks:
        return
    first = entries[0]
    ranked = rank_hall_of_fame(first.period_type, first.period_key, now=now, top_only=False)
    blocked = blocked_post_ids(entries)
    candidates = [c for c in ranked.get(first.scope, []) if c[0].id not in blocked]
    HallOfFameEntry.objects.bulk_create(
        provisional_entry(first.period_type, first.period_key, first.scope, rank, candidate)
        for rank, candidate in zip(open_ranks, candidates, strict=False)
    )


def _invalidate_on_commit(entry: HallOfFameEntry, author_ids: Iterable[int | None]) -> None:
    transaction.on_commit(
        partial(
            invalidate_hof_cache,
            entry.period_type,
            entry.period_key,
            [entry.scope],
            list(author_ids),
        )
    )


def revoke_hof_entry(entry: HallOfFameEntry, *, by, reason: str) -> HallOfFameEntry:
    """Take an entry out of the Hall of Fame and refill its place. Returns the revoked entry."""
    reason = reason.strip()
    if not reason:
        raise RuleViolation("reason_required", "Give a reason to revoke an entry.", 422)
    with transaction.atomic():
        entries = _lock_scope(entry.period_type, entry.period_key, entry.scope)
        current = next((e for e in entries if e.pk == entry.pk), None)
        if current is None:
            raise RuleViolation("not_found", "Hall of Fame entry not found.", 404)
        if current.status == Status.REVOKED:
            raise RuleViolation("already_revoked", "This entry is already revoked.", 409)
        _revoke_and_refill(
            entries, {current.pk: f"admin {by.get_username()}: {reason}"}, timezone.now()
        )
        _invalidate_on_commit(current, [current.author_id])
    return current


def _rejections(
    entries: list[HallOfFameEntry], posts: dict[int, Post], due_before: datetime, now: datetime
) -> dict[int, str]:
    """Why these provisional entries can't be published (pk -> reason).

    A strike or deactivation may be undone during the review, so an entry is only revoked over
    its author once its window ends.
    """
    reasons = {}
    for entry in entries:
        post = posts.get(entry.post_id)
        if post is None:
            reasons[entry.pk] = "system: post deleted during review"
        elif post.apex_status == Post.ApexStatus.EXCLUDED:
            reasons[entry.pk] = "system: post excluded from The Apex"
        elif entry.awarded_at > due_before:
            continue
        elif not post.author.is_active:
            reasons[entry.pk] = AUTHOR_INACTIVE
        elif is_apex_banned(post.author, now):
            reasons[entry.pk] = AUTHOR_BANNED
    return reasons


def _review_scope(period_type: str, period_key: str, scope: str, now: datetime) -> int:
    """Revoke a scope's rejected provisional entries, publish the due ones. Returns published."""
    due_before = now - timedelta(hours=settings.APEX_HOF_REVIEW_HOURS)
    with transaction.atomic():
        entries = _lock_scope(period_type, period_key, scope)
        provisional = [entry for entry in entries if entry.status == Status.PROVISIONAL]
        posts = Post.objects.select_related("author").in_bulk(
            [entry.post_id for entry in provisional if entry.post_id is not None]
        )
        reasons = _rejections(provisional, posts, due_before, now)
        if reasons:
            _revoke_and_refill(entries, reasons, now)

        # Held posts stay provisional until an admin decides.
        due = [
            entry
            for entry in provisional
            if entry.status == Status.PROVISIONAL
            and entry.awarded_at <= due_before
            and posts[entry.post_id].apex_status == Post.ApexStatus.ELIGIBLE
        ]
        if due:
            HallOfFameEntry.objects.filter(pk__in=[entry.pk for entry in due]).update(
                status=Status.PUBLISHED, published_at=now
            )
            _invalidate_on_commit(due[0], {entry.author_id for entry in due})
    return len(due)


def publish_provisional_hof(now: datetime | None = None) -> int:
    """Review every scope with provisional entries. Returns how many were published.

    Each scope has its own transaction, so one that fails is retried next hour without
    holding up the others.
    """
    now = now or timezone.now()
    scopes = (
        HallOfFameEntry.objects.filter(status=Status.PROVISIONAL)
        .order_by("period_type", "period_key", "scope")
        .values_list("period_type", "period_key", "scope")
        .distinct()
    )
    published = 0
    for period_type, period_key, scope in list(scopes):
        try:
            period_end = period_bounds(period_type, period_key)[1]
            if period_end > now:
                continue  # computed early with allow_open
            entries = HallOfFameEntry.objects.filter(
                period_type=period_type, period_key=period_key, scope=scope
            )
            if any(is_unfinished(entry, period_end) for entry in entries):
                # Normally the scheduled compute has done this already. The new entries get a
                # full review window.
                compute_hall_of_fame(period_type, period_key, now=now)
            published += _review_scope(period_type, period_key, scope, now)
        except Exception:
            logger.exception(
                "Hall of Fame review failed for %s %s [%s]", period_type, period_key, scope
            )
    return published
