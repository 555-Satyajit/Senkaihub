from django.db import IntegrityError, transaction
from django.utils import timezone

from common.errors import RuleViolation

from .models import IntegritySignal
from .signals import integrity_signal_resolved

MAX_RESOLUTION_NOTE = 500


def _dedupe_lookup(kind: str, post, upload, dedupe_key: str) -> dict:
    # Mirrors the two partial unique constraints on IntegritySignal.
    if post is not None:
        return {"kind": kind, "post": post, "dedupe_key": dedupe_key}
    if upload is not None:
        return {"kind": kind, "upload": upload, "dedupe_key": dedupe_key}
    raise ValueError("A dedupe_key needs a post or an upload to dedupe against.")


def record_signal(
    *,
    kind: str,
    severity: str,
    post=None,
    upload=None,
    subject_user=None,
    details: dict | None = None,
    dedupe_key: str = "",
    created_by=None,
) -> IntegritySignal:
    """Record one piece of evidence.

    With a dedupe_key this is idempotent per (kind, post) or (kind, upload): a repeat returns the
    existing row with `details` merged in, even when two detectors race on the same key.
    """
    kind = IntegritySignal.Kind(kind)
    severity = IntegritySignal.Severity(severity)
    details = details or {}
    fields = {
        "kind": kind,
        "severity": severity,
        "post": post,
        "upload": upload,
        "subject_user": subject_user,
        "details": details,
        "dedupe_key": dedupe_key,
        "created_by": created_by,
    }
    if not dedupe_key:
        return IntegritySignal.objects.create(**fields)

    lookup = _dedupe_lookup(kind, post, upload, dedupe_key)
    with transaction.atomic():
        existing = IntegritySignal.objects.select_for_update().filter(**lookup).first()
        if existing is None:
            try:
                with transaction.atomic():  # savepoint: a concurrent detector may win the insert
                    return IntegritySignal.objects.create(**fields)
            except IntegrityError:
                existing = IntegritySignal.objects.select_for_update().get(**lookup)
        if details:
            existing.details = {**existing.details, **details}
            existing.save(update_fields=["details"])
        return existing


def attach_upload_signals(upload, post) -> int:
    """Move an upload's unattached signals onto the post created from it. Returns rows moved."""
    return IntegritySignal.objects.filter(upload=upload, post__isnull=True).update(post=post)


def resolve_signal(signal: IntegritySignal, *, by, confirmed: bool, note: str = "") -> None:
    """Confirm or dismiss an open signal, then send `integrity_signal_resolved` once.

    The status change and every receiver run in one transaction, so a failing receiver leaves
    the signal open. Resolving a signal twice raises instead of firing receivers again.
    """
    note = note.strip()
    if len(note) > MAX_RESOLUTION_NOTE:
        raise RuleViolation(
            "note_too_long", f"Resolution note must be {MAX_RESOLUTION_NOTE} characters or fewer."
        )
    status = IntegritySignal.Status.CONFIRMED if confirmed else IntegritySignal.Status.DISMISSED
    now = timezone.now()
    with transaction.atomic():
        updated = IntegritySignal.objects.filter(
            pk=signal.pk, status=IntegritySignal.Status.OPEN
        ).update(status=status, resolved_by=by, resolved_at=now, resolution_note=note)
        if not updated:
            raise RuleViolation(
                "signal_already_resolved", "This signal is already resolved.", status=409
            )
        signal.status, signal.resolved_by, signal.resolved_at = status, by, now
        signal.resolution_note = note
        integrity_signal_resolved.send(sender=IntegritySignal, integrity_signal=signal)
