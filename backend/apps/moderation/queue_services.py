"""Decisions made on the admin integrity queue.

Separate from services.py so posts can import that module without a circular import.
"""

import hashlib
import json
from collections.abc import Collection

from django.core.serializers.json import DjangoJSONEncoder
from django.db import models, transaction

from apps.posts.models import Post
from apps.posts.services import (
    AI_CONFLICT_HOLD_REASON,
    exclude_post,
    hold_post,
    release_post,
)
from common.errors import RuleViolation

from .models import IntegritySignal
from .report_services import reports_settled
from .services import lock_reporters, resolve_signal, update_resolution_note


class QueueAction(models.TextChoices):
    DISMISS = "dismiss"
    CONFIRM = "confirm"
    HOLD = "hold"


def evidence_token(signal: IntegritySignal) -> str:
    """Identifies a signal and what it says. Detectors can add details to an existing signal."""
    content = json.dumps(
        [signal.kind, signal.severity, signal.details], sort_keys=True, cls=DjangoJSONEncoder
    )
    return f"{signal.pk}:{hashlib.sha256(content.encode()).hexdigest()[:16]}"


def decide_post(
    post_id: int, action: str, *, by, seen_evidence: Collection[str], note: str = ""
) -> tuple[Post, int]:
    """Apply one decision to a post and all its open signals. Returns (post, open signals).

    Dismiss resolves the signals and releases the post, confirm resolves them and excludes it,
    and hold keeps them open. It all happens in one transaction. `seen_evidence` holds the
    evidence_token of each signal the admin was shown: anything new or changed since must be
    reviewed first.
    """
    action = QueueAction(action)
    note = note.strip()
    with transaction.atomic():
        # Locking the post also blocks new signals on it (their foreign key needs the row).
        post = Post.objects.select_for_update().filter(pk=post_id).first()
        if post is None:
            raise RuleViolation("not_found", "That post was deleted.", status=404)
        signals = list(
            IntegritySignal.objects.select_for_update()
            .filter(post=post, status=IntegritySignal.Status.OPEN)
            .order_by("pk")
        )
        if not signals:
            raise RuleViolation(
                "already_reviewed", "Another admin already reviewed that post.", status=409
            )
        if not {evidence_token(signal) for signal in signals} <= set(seen_evidence):
            raise RuleViolation(
                "new_evidence", "New evidence arrived for that post. Review it again.", status=409
            )

        if action == QueueAction.HOLD:
            if note:
                for signal in signals:
                    update_resolution_note(signal, note)
        else:
            lock_reporters(signals)
            for signal in signals:
                # An empty note keeps what an earlier hold or admin edit wrote.
                resolve_signal(
                    signal,
                    by=by,
                    confirmed=action == QueueAction.CONFIRM,
                    note=note or signal.resolution_note,
                )

        reason = f"admin {by.get_username()}" + (f": {note}" if note else "")
        if action == QueueAction.HOLD:
            hold_post(post, reason)
        elif action == QueueAction.CONFIRM:
            exclude_post(post, reason)
        else:
            release_post(post)
    return post, len(signals)


def _ai_conflict_settled(post: Post) -> bool:
    """Whether AI tags hold this post but no signal is open or was confirmed since the hold."""
    if post.apex_status != Post.ApexStatus.HELD or post.apex_status_reason != (
        AI_CONFLICT_HOLD_REASON
    ):
        return False
    still_stands = models.Q(status=IntegritySignal.Status.OPEN) | models.Q(
        status=IntegritySignal.Status.CONFIRMED, resolved_at__gte=post.apex_status_changed_at
    )
    return not IntegritySignal.objects.filter(still_stands, post=post).exists()


def decide_signal(signal: IntegritySignal, *, by, confirmed: bool, note: str = "") -> None:
    """Confirm or dismiss one signal outside the queue.

    Dismissing the last evidence that held a post releases it: with no open signals left, the post
    would stay held without ever showing up in the queue again.
    """
    with transaction.atomic():
        # Same lock order as decide_post and report_post: the post first, then its signals.
        post = Post.objects.select_for_update().filter(pk=signal.post_id).first()
        resolve_signal(signal, by=by, confirmed=confirmed, note=note)
        if post is None or confirmed:
            return
        reports_done = signal.kind == IntegritySignal.Kind.REPORT and reports_settled(post)
        if reports_done or _ai_conflict_settled(post):
            release_post(post)
