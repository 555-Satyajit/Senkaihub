from django.utils import timezone

from apps.exports.models import DataExport
from apps.exports.services import EXPORT_EVERY, LINK_SECONDS
from apps.media import storage
from apps.users.models import User
from common.errors import RuleViolation

Status = DataExport.Status


def latest_export(user: User) -> dict | None:
    """The one that the settings page shows, or None before the first and after it is gone."""
    export = DataExport.objects.filter(user=user).order_by("-created_at").first()
    if export is None or (export.status == Status.READY and export.expires_at <= timezone.now()):
        return None
    return export_out(export)


def export_out(export: DataExport) -> dict:
    return {
        "id": export.pk,
        "status": export.status,
        "size": export.size,
        "created_at": export.created_at,
        "expires_at": export.expires_at,
        "next_request_at": (
            export.created_at + EXPORT_EVERY if export.status == Status.READY else None
        ),
    }


def download_link(user: User, export_id) -> str:
    """Works for a few minutes, for whoever has it. Somebody else's export is not found."""
    export = DataExport.objects.filter(
        pk=export_id, user=user, status=Status.READY, expires_at__gt=timezone.now()
    ).first()
    if export is None:
        raise RuleViolation("export_not_found", "This download is gone.", status=404)
    return storage.presigned_private_url(
        export.key, expires_in=LINK_SECONDS, filename="senkaihub-data.zip"
    )
