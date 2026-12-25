import re
from datetime import datetime
from urllib.parse import unquote

from apps.media import storage
from apps.media.models import MediaUpload

_HEX_ID = re.compile(r"[0-9a-f]{32}")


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
    """Whether any URL points at a file of a post upload, however the URL is written.

    Result files are named after their upload's id, so this looks for the id instead of comparing
    whole URLs, which a query string or percent-encoding would defeat.
    """
    ids = {match for url in urls for match in _HEX_ID.findall(unquote(url))}
    return bool(ids) and MediaUpload.objects.filter(pk__in=ids, kind=MediaUpload.Kind.POST).exists()
