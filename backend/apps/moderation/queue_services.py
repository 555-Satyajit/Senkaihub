"""Decisions made on the admin integrity queue.

Separate from services.py so posts can import that module without a circular import.
"""

from collections.abc import Collection

from django.db import models, transaction

from apps.posts.models import Post
from apps.posts.services import exclude_post, hold_post, release_post
from common.errors import RuleViolation

from .models import IntegritySignal
from .services import resolve_signal, update_resolution_note


class QueueAction(models.TextChoices):
    DISMISS = "dismiss"
    CONFIRM = "confirm"
    HOLD = "hold"


def decide_post(
    post_id: int, action: str, *, by, seen_evidence: Collection[str], note: str = ""
) -> tuple[Post, int]:
    """Apply one decision to a post and all its open signals. Returns (post, open signals).

    Dismiss resolves the signals and releases the post, confirm resolves them and excludes it,
    and hold keeps them open. It all happens in one transaction. `seen_evidence` holds the
    `evidence_token` of each signal the admin was shown: a signal that is new, or that gained
    evidence since (e.g. another report), must be reviewed first.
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
        if not {signal.evidence_token for signal in signals} <= set(seen_evidence):
            raise RuleViolation(
                "new_evidence", "New evidence arrived for that post. Review it again.", status=409
            )

        if action == QueueAction.HOLD:
            if note:
                for signal in signals:
                    update_resolution_note(signal, note)
        else:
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
