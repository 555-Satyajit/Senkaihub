from django.db.models import Count, QuerySet

from .models import IntegritySignal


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
