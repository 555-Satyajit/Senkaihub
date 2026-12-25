import re
from datetime import datetime

from apps.media import storage
from apps.media.models import MediaUpload

_POST_FILE = re.compile(r"posts/\d+/([0-9a-f]{32})(?:_thumb)?\.webp")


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


def mentions_post_upload(*urls: str) -> bool:
    """Whether any URL is a file of a post upload. Result files are named after the upload's id.

    Only knows the exact URLs we hand out; create_post refuses any other way of writing them.
    """
    keys = [storage.key_from_public_url(url) or "" for url in urls]
    ids = {match[1] for key in keys if (match := _POST_FILE.fullmatch(key))}
    return bool(ids) and MediaUpload.objects.filter(pk__in=ids, kind=MediaUpload.Kind.POST).exists()
