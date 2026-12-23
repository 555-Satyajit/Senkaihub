from datetime import datetime

from apps.media import storage
from apps.media.models import MediaUpload


def upload_for_owner(owner, upload_id, kind: str) -> MediaUpload | None:
    return MediaUpload.objects.filter(pk=upload_id, owner=owner, kind=kind).first()


def uploads_started_since(owner, since: datetime, kind: str) -> int:
    return MediaUpload.objects.filter(owner=owner, kind=kind, created_at__gte=since).count()


def ready_banner_for_url(owner, url: str) -> MediaUpload | None:
    """The owner's processed banner upload behind `url`, if it is one."""
    key = storage.key_from_public_url(url)
    if key is None:
        return None
    return MediaUpload.objects.filter(
        owner=owner, kind=MediaUpload.Kind.BANNER, status=MediaUpload.Status.READY, result_key=key
    ).first()
