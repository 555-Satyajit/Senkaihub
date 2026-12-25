import re
from datetime import datetime
from uuid import UUID

from django.db import connection

from apps.media import storage
from apps.media.models import MediaUpload
from apps.media.scanners.phash import distance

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


MAX_SIMILAR = 20

_SIMILAR_SQL = """
SELECT * FROM (
    SELECT upload.id, post.id AS post_id, LEAST(
        bit_count((upload.phash # %s::bigint)::bit(64)),
        bit_count((upload.phash # %s::bigint)::bit(64))
    )::int AS distance
    FROM media_mediaupload upload
    JOIN posts_post post ON post.image_upload_id = upload.id
    WHERE upload.phash IS NOT NULL AND upload.owner_id <> %s
) candidate
WHERE distance <= %s
ORDER BY distance, post_id
LIMIT %s
"""


def find_similar_post_uploads(
    phash: int, phash_mirror: int, exclude_owner_id: int, max_distance: int
) -> list[tuple[UUID, int, int]]:
    """(upload id, post id, distance) of other people's posts that look the same, closest first.

    Reads every hashed post: fine up to about a million of them.
    """
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute(
                _SIMILAR_SQL, [phash, phash_mirror, exclude_owner_id, max_distance, MAX_SIMILAR]
            )
            return cursor.fetchall()
    # Tests run on SQLite, which can't count bits.
    rows = (
        MediaUpload.objects.filter(phash__isnull=False, post__isnull=False)
        .exclude(owner=exclude_owner_id)
        .values_list("pk", "post__pk", "phash")
    )
    found = [
        (upload_id, post_id, min(distance(other, phash), distance(other, phash_mirror)))
        for upload_id, post_id, other in rows
    ]
    close = [match for match in found if match[2] <= max_distance]
    return sorted(close, key=lambda match: (match[2], match[1]))[:MAX_SIMILAR]
