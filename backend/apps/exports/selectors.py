from django.db.models import QuerySet
from django.utils import timezone

from apps.exports.models import DataExport
from apps.exports.services import EXPORT_EVERY, LINK_SECONDS
from apps.media import storage
from apps.users.models import User
from common.errors import RuleViolation

Status = DataExport.Status


def _downloadable(user: User) -> QuerySet[DataExport]:
    now = timezone.now()
    return DataExport.objects.filter(user=user, status=Status.READY, expires_at__gt=now)


def latest_export(user: User) -> dict | None:
    """How the newest one is doing, and the file that can be downloaded. That may be an earlier
    one, while the newest is being built or after it failed. None when there is nothing to show."""
    newest = DataExport.objects.filter(user=user).order_by("-created_at").first()
    file = _downloadable(user).order_by("-created_at").first()
    if newest is None or (newest.status == Status.READY and file is None):
        return None
    return {
        "status": newest.status,
        "created_at": newest.created_at,
        "next_request_at": (
            newest.created_at + EXPORT_EVERY if newest.status == Status.READY else None
        ),
        "file": file and {"id": file.pk, "size": file.size, "expires_at": file.expires_at},
    }


def download_link(user: User, export_id) -> str:
    """Works for a few minutes, for whoever has it. Somebody else's export is not found."""
    export = _downloadable(user).filter(pk=export_id).first()
    if export is None:
        raise RuleViolation("export_not_found", "This download is gone.", status=404)
    return storage.presigned_private_url(
        export.key, expires_in=LINK_SECONDS, filename="senkaihub-data.zip"
    )
