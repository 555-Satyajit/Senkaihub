from collections.abc import Collection

from django.db.models import QuerySet
from django.utils import timezone

from apps.clans.models import ClanApplication


def close_applications(applications: QuerySet[ClanApplication], status: str, *, by=None) -> int:
    """Give the pending ones among `applications` their final status. Returns how many there were.

    Call it in a transaction. Rows are locked by id, so two callers that close overlapping sets
    (a clan disbanding, an applicant joining elsewhere) wait for each other, never deadlock.
    """
    pending: Collection[int] = [
        application.pk
        for application in applications.filter(status=ClanApplication.Status.PENDING)
        .select_for_update()
        .order_by("pk")
    ]
    return ClanApplication.objects.filter(pk__in=pending).update(
        status=status, decided_by=by, decided_at=timezone.now()
    )
