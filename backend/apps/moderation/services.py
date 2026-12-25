from collections.abc import Collection

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from common.errors import RuleViolation

from .models import IntegritySignal, Report
from .signals import integrity_signal_resolved

MAX_RESOLUTION_NOTE = 500


def _clean_note(note: str) -> str:
    note = note.strip()
    if len(note) > MAX_RESOLUTION_NOTE:
        raise RuleViolation(
            "note_too_long", f"Resolution note must be {MAX_RESOLUTION_NOTE} characters or fewer."
        )
    return note


def _find_deduped(kind: str, post, upload, dedupe_key: str) -> IntegritySignal | None:
    """Locked row matching either dedupe identity; the post identity wins if both exist."""
    rows = IntegritySignal.objects.select_for_update().filter(kind=kind, dedupe_key=dedupe_key)
    if post is not None and (row := rows.filter(post=post).first()) is not None:
        return row
    if upload is not None:
        return rows.filter(upload=upload).first()
    return None


def _upsert_deduped(fields: dict) -> IntegritySignal:
    """Create the signal, or merge into the row that already holds one of its dedupe keys."""
    kind, post, upload = fields["kind"], fields["post"], fields["upload"]
    existing = _find_deduped(kind, post, upload, fields["dedupe_key"])
    with transaction.atomic():  # savepoint, so the caller can retry after an IntegrityError
        if existing is None:
            return IntegritySignal.objects.create(**fields)
        update_fields = []
        if fields["details"]:
            existing.details = {**existing.details, **fields["details"]}
            update_fields.append("details")
        if post is not None and existing.post_id is None:
            existing.post = post
            update_fields.append("post")
        if update_fields:
            existing.save(update_fields=update_fields)
        return existing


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

    With a dedupe_key this is idempotent per (kind, post) and per (kind, upload): a repeat
    returns the existing row with `details` merged in, even when two detectors race on the same
    key. A repeat that adds the post to an upload-only signal attaches it.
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
    if post is None and upload is None:
        raise ValueError("A dedupe_key needs a post or an upload to dedupe against.")

    with transaction.atomic():
        try:
            return _upsert_deduped(fields)
        except IntegrityError:
            return _upsert_deduped(fields)  # a concurrent insert won; it's visible now


def attach_upload_signals(upload, post) -> int:
    """Move an upload's unattached signals onto the post created from it. Returns rows moved.

    An upload signal whose (kind, dedupe_key) the post already has is still attached, as its own
    row: its key moves into `details["dedupe_key"]` so neither piece of evidence is lost.
    """
    with transaction.atomic():
        rows = list(
            IntegritySignal.objects.select_for_update()
            .filter(upload=upload, post__isnull=True)
            .order_by("pk")
        )
        taken = set(
            IntegritySignal.objects.filter(post=post)
            .exclude(dedupe_key="")
            .values_list("kind", "dedupe_key")
        )
        for row in rows:
            row.post = post
            update_fields = ["post"]
            if row.dedupe_key and (row.kind, row.dedupe_key) in taken:
                row.details = {**row.details, "dedupe_key": row.dedupe_key}
                row.dedupe_key = ""
                update_fields += ["details", "dedupe_key"]
            elif row.dedupe_key:
                taken.add((row.kind, row.dedupe_key))
            row.save(update_fields=update_fields)
    return len(rows)


def update_resolution_note(signal: IntegritySignal, note: str) -> None:
    """Change only the note, so a stale admin form can't undo a resolution."""
    note = _clean_note(note)
    IntegritySignal.objects.filter(pk=signal.pk).update(resolution_note=note)
    signal.resolution_note = note


def lock_reporters(
    signals: Collection[IntegritySignal], *, also: Collection[int] = ()
) -> list[int]:
    """Lock everyone who reported these signals, in id order like recompute_trust_levels.

    `also` adds users the same transaction will write to later, such as an author getting a strike.

    Call it once for all signals of a transaction: locking per signal could deadlock with that job.
    """
    reporters = Report.objects.filter(signal__in=signals).order_by().values("reporter_id")
    users = get_user_model().objects.select_for_update(no_key=True)
    users = users.filter(Q(pk__in=reporters) | Q(pk__in=also))
    return list(users.order_by("pk").values_list("pk", flat=True))


def resolve_signal(signal: IntegritySignal, *, by, confirmed: bool, note: str = "") -> None:
    """Confirm or dismiss an open signal, then send `integrity_signal_resolved` once.

    The status change and every receiver run in one transaction, so a failing receiver leaves
    the signal open. Resolving a signal twice raises instead of firing receivers again.
    """
    note = _clean_note(note)
    status = IntegritySignal.Status.CONFIRMED if confirmed else IntegritySignal.Status.DISMISSED
    now = timezone.now()
    with transaction.atomic():
        updated = IntegritySignal.objects.filter(
            pk=signal.pk, status=IntegritySignal.Status.OPEN
        ).update(status=status, resolved_by=by, resolved_at=now, resolution_note=note)
        if not updated:
            if not IntegritySignal.objects.filter(pk=signal.pk).exists():
                raise RuleViolation("not_found", "Signal not found.", status=404)
            raise RuleViolation(
                "signal_already_resolved", "This signal is already resolved.", status=409
            )
        signal.status, signal.resolved_by, signal.resolved_at = status, by, now
        signal.resolution_note = note
        integrity_signal_resolved.send(sender=IntegritySignal, integrity_signal=signal)
