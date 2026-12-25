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

from .models import IntegritySignal, Report, Strike
from .report_services import reports_settled
from .saucenao import REVERSE_IMAGE_HOLD_REASON
from .services import lock_reporters, resolve_signal, update_resolution_note
from .shard_anomalies import ANOMALY_HOLD_REASON
from .strike_services import issue_strike

# Holds that end when an admin dismisses the last open signal. Reports have their own rule.
DETECTOR_HOLD_REASONS = frozenset(
    {AI_CONFLICT_HOLD_REASON, ANOMALY_HOLD_REASON, REVERSE_IMAGE_HOLD_REASON}
)
# Detector signals that hold a post by themselves. A post reports already held keeps "reports" as
# its reason, so these have to be looked up before dismissed reports release it.
_HOLDS_ALONE = (
    models.Q(kind=IntegritySignal.Kind.REVERSE_IMAGE_MATCH, severity=IntegritySignal.Severity.HIGH)
    | models.Q(kind=IntegritySignal.Kind.SHARD_ANOMALY, details__holds=True)
    | models.Q(kind=IntegritySignal.Kind.PROVENANCE_CONFLICT)
)


class QueueAction(models.TextChoices):
    DISMISS = "dismiss"
    CONFIRM = "confirm"
    HOLD = "hold"
    STRIKE = "strike"  # confirm, and give the author a strike


def evidence_token(signal: IntegritySignal) -> str:
    """Identifies a signal and what it says. Detectors can add details to an existing signal."""
    content = json.dumps(
        [signal.kind, signal.severity, signal.details], sort_keys=True, cls=DjangoJSONEncoder
    )
    return f"{signal.pk}:{hashlib.sha256(content.encode()).hexdigest()[:16]}"


_STRIKE_REASONS = {
    IntegritySignal.Kind.DUPLICATE_IMAGE: Strike.Reason.STOLEN_ART,
    IntegritySignal.Kind.REVERSE_IMAGE_MATCH: Strike.Reason.STOLEN_ART,
    IntegritySignal.Kind.AI_METADATA: Strike.Reason.UNDISCLOSED_AI,
    IntegritySignal.Kind.PROVENANCE_CONFLICT: Strike.Reason.UNDISCLOSED_AI,
    IntegritySignal.Kind.NSFW: Strike.Reason.NSFW,
}
_REPORT_STRIKE_REASONS = {
    Report.Reason.STOLEN_ART: Strike.Reason.STOLEN_ART,
    Report.Reason.UNDISCLOSED_AI: Strike.Reason.UNDISCLOSED_AI,
    Report.Reason.NSFW: Strike.Reason.NSFW,
}


def _strike_reason(signal: IntegritySignal, post: Post) -> str:
    """The offence this signal points to, or "" if the post itself disproves it."""
    if signal.kind == IntegritySignal.Kind.REPORT:
        reason = _REPORT_STRIKE_REASONS.get(signal.details.get("reason"), Strike.Reason.OTHER)
    else:
        reason = _STRIKE_REASONS.get(signal.kind, Strike.Reason.OTHER)
    # Every upload with AI tags gets a signal, also when its author said it was AI.
    if reason == Strike.Reason.UNDISCLOSED_AI and post.provenance != Post.Provenance.ORIGINAL:
        return ""
    return reason


def suggested_strike_reason(signals: Collection[IntegritySignal], post: Post) -> str:
    """The most serious reason this evidence supports, in Strike.Reason order, or ""."""
    found = {_strike_reason(signal, post) for signal in signals}
    return next((reason for reason in Strike.Reason if reason in found), "")


def decide_post(
    post_id: int,
    action: str,
    *,
    by,
    seen_evidence: Collection[str],
    note: str = "",
    strike_reason: str = "",
) -> tuple[Post, int]:
    """Apply one decision to a post and all its open signals. Returns (post, open signals).

    Dismiss resolves the signals and releases the post, confirm resolves them and excludes it,
    and hold keeps them open. Strike confirms and gives the author one strike for `strike_reason`;
    a second click finds no open signals left, so it can't give another. It all happens in one
    transaction. `seen_evidence` holds the
    evidence_token of each signal the admin was shown: anything new or changed since must be
    reviewed first.
    """
    action = QueueAction(action)
    note = note.strip()
    if action == QueueAction.STRIKE and strike_reason not in Strike.Reason.values:
        raise RuleViolation("strike_reason_required", "Choose a reason for the strike.", status=422)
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
            # The author too: locking them later, out of id order, could deadlock.
            struck = [post.author_id] if action == QueueAction.STRIKE else []
            lock_reporters(signals, also=struck)
            for signal in signals:
                # An empty note keeps what an earlier hold or admin edit wrote.
                resolve_signal(
                    signal,
                    by=by,
                    confirmed=action != QueueAction.DISMISS,
                    note=note or signal.resolution_note,
                )

        reason = f"admin {by.get_username()}" + (f": {note}" if note else "")
        if action == QueueAction.HOLD:
            hold_post(post, reason)
        elif action == QueueAction.DISMISS:
            release_post(post)
        else:
            exclude_post(post, reason)
        if action == QueueAction.STRIKE:
            grounds = (s for s in signals if _strike_reason(s, post) == strike_reason)
            issue_strike(post.author, strike_reason, by=by, signal=next(grounds, signals[0]))
    return post, len(signals)


def _automatic_hold_settled(post: Post) -> bool:
    """Whether reports or a detector hold this post, but nothing that justifies it still stands.

    Evidence stands while its signal is open, or if it was confirmed since the hold.
    """
    by_detector = post.apex_status_reason in DETECTOR_HOLD_REASONS
    if post.apex_status != Post.ApexStatus.HELD or not (by_detector or reports_settled(post)):
        return False
    still_stands = models.Q(status=IntegritySignal.Status.OPEN) | models.Q(
        status=IntegritySignal.Status.CONFIRMED, resolved_at__gte=post.apex_status_changed_at
    )
    standing = IntegritySignal.objects.filter(still_stands, post=post)
    return not (standing if by_detector else standing.filter(_HOLDS_ALONE)).exists()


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
        if _automatic_hold_settled(post):
            release_post(post)
