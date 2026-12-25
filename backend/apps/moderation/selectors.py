from django.db.models import (
    Case,
    Count,
    Exists,
    Max,
    Min,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
    When,
)
from django.db.models.functions import Coalesce, Now

from apps.posts.models import OriginalProof, Post

from .models import IntegritySignal, Strike


def open_signals_for_post(post) -> QuerySet[IntegritySignal]:
    """Open signals on a post, newest first."""
    return IntegritySignal.objects.filter(post=post, status=IntegritySignal.Status.OPEN).order_by(
        "-created_at", "-id"
    )


def open_signal_counts() -> dict[str, int]:
    """Number of open signals per kind (kinds with none are omitted)."""
    rows = (
        IntegritySignal.objects.filter(status=IntegritySignal.Status.OPEN)
        .values("kind")
        .annotate(n=Count("id"))
        .order_by()
    )
    return {row["kind"]: row["n"] for row in rows}


_SEVERITY_RANK = {
    IntegritySignal.Severity.LOW: 1,
    IntegritySignal.Severity.MEDIUM: 2,
    IntegritySignal.Severity.HIGH: 3,
}


def _severity_rank(field: str) -> Case:
    return Case(*[When(**{field: value}, then=rank) for value, rank in _SEVERITY_RANK.items()])


# A value of the queue's `kind` filter next to IntegritySignal.Kind: Verified OC proofs to review.
PROOF_KIND = "proof"


def review_queue(*, kind: str = "", severity: str = "", apex_status: str = "") -> QuerySet[Post]:
    """Posts with open signals or a pending proof: highest severity first, then the longest wait.

    `kind` and `severity` must match the same open signal. Every open signal of a listed post is
    in `post.open_signals` and its pending proof, if any, in `post.pending_proofs`, whatever the
    filters, so a decision is never made on partial evidence. A proof has no severity: posts with
    only a proof come last, and a severity filter leaves them out.
    """
    is_open = Q(integrity_signals__status=IntegritySignal.Status.OPEN)
    matching = IntegritySignal.objects.filter(
        post=OuterRef("pk"), status=IntegritySignal.Status.OPEN
    )
    pending = OriginalProof.objects.filter(status=OriginalProof.Status.PENDING)
    has_proof = Exists(pending.filter(post=OuterRef("pk")))
    if severity:
        matching = matching.filter(severity=severity)
    if kind == PROOF_KIND:
        posts = Post.objects.filter(has_proof)
        if severity:
            posts = posts.filter(Exists(matching))
    elif kind or severity:
        posts = Post.objects.filter(Exists(matching.filter(kind=kind) if kind else matching))
    else:
        posts = Post.objects.filter(Exists(matching) | has_proof)
    if apex_status:
        posts = posts.filter(apex_status=apex_status)

    open_signals = IntegritySignal.objects.filter(status=IntegritySignal.Status.OPEN).order_by(
        _severity_rank("severity").desc(), "created_at", "id"
    )
    strikes = (
        Strike.objects.active()
        .filter(user=OuterRef("author"))
        .order_by()
        .values("user")
        .annotate(n=Count("pk"))
        .values("n")
    )
    return (
        posts.annotate(
            # Without open signals both would be null, which Postgres sorts first.
            top_severity=Coalesce(
                Max(_severity_rank("integrity_signals__severity"), filter=is_open), 0
            ),
            waiting_since=Coalesce(
                Min("integrity_signals__created_at", filter=is_open),
                Subquery(pending.filter(post=OuterRef("pk")).values("created_at")[:1]),
                Now(),
            ),
            author_strikes=Coalesce(Subquery(strikes), 0),
        )
        .select_related("author")
        .prefetch_related(
            Prefetch("integrity_signals", queryset=open_signals, to_attr="open_signals"),
            Prefetch(
                "proofs", queryset=pending.prefetch_related("uploads"), to_attr="pending_proofs"
            ),
        )
        .order_by("-top_severity", "waiting_since", "id")
    )
