import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.media import images, selectors, storage
from apps.media.models import MediaUpload
from common.errors import RuleViolation

logger = logging.getLogger(__name__)

ALLOWED_CONTENT_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
UPLOAD_URL_TTL = 300  # seconds the browser has to PUT the file
UPLOADS_PER_HOUR = 20
# An upload that sits in a state longer than this is treated as lost (e.g. no worker running).
PENDING_TIMEOUT = timedelta(minutes=10)
PROCESSING_TIMEOUT = timedelta(minutes=2)
BANNER_CACHE_CONTROL = "public, max-age=31536000, immutable"

ERROR_MESSAGES = {
    "invalid_image": "That file isn't a JPEG, PNG, or WebP image we can read.",
    "image_too_small": f"Use an image at least {images.MIN_WIDTH}×{images.MIN_HEIGHT} pixels.",
    "image_too_large": "That image has too many pixels. Try a smaller one.",
    "file_too_large": "That file is too large.",
    "upload_missing": "The upload didn't reach our storage. Try again.",
    "timed_out": "Processing took too long. Try again.",
    "processing_error": "We couldn't process that image. Try again.",
}


def error_message(code: str) -> str:
    return ERROR_MESSAGES.get(code, ERROR_MESSAGES["processing_error"])


def start_banner_upload(owner, *, content_type: str, size: int) -> tuple[MediaUpload, str]:
    """Record a pending upload and return it with a presigned URL the browser PUTs the file to."""
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise RuleViolation("unsupported_type", "Upload a JPEG, PNG, or WebP image.")
    max_mb = settings.MEDIA_BANNER_MAX_BYTES // (1024 * 1024)
    if not 0 < size <= settings.MEDIA_BANNER_MAX_BYTES:
        raise RuleViolation("file_too_large", f"Banners can be up to {max_mb} MB.")
    hour_ago = timezone.now() - timedelta(hours=1)
    if selectors.uploads_started_since(owner, hour_ago) >= UPLOADS_PER_HOUR:
        raise RuleViolation(
            "too_many_uploads", "You've uploaded a lot of banners. Try again later.", status=429
        )

    discard_unused_banners(owner)
    upload_id = uuid.uuid4()
    upload = MediaUpload.objects.create(
        id=upload_id,
        owner=owner,
        kind=MediaUpload.Kind.BANNER,
        content_type=content_type,
        bytes=size,
        source_key=f"uploads/banners/{owner.id}/{upload_id.hex}",
    )
    url = storage.presigned_put_url(
        upload.source_key, content_type=content_type, content_length=size, expires_in=UPLOAD_URL_TTL
    )
    return upload, url


def _owned(owner, upload_id) -> MediaUpload:
    upload = selectors.upload_for_owner(owner, upload_id)
    if upload is None:
        raise RuleViolation("not_found", "Upload not found.", status=404)
    return upload


def confirm_upload(owner, upload_id) -> MediaUpload:
    """The browser finished its PUT: queue processing. Confirming twice is harmless."""
    from apps.media.tasks import process_banner_upload_task

    upload = _owned(owner, upload_id)
    if upload.status != MediaUpload.Status.PENDING:
        return upload
    upload.status = MediaUpload.Status.PROCESSING
    upload.save(update_fields=["status", "updated_at"])
    transaction.on_commit(lambda: process_banner_upload_task.delay(str(upload.id)))
    return upload


def upload_status(owner, upload_id) -> MediaUpload:
    """The upload's current state; marks it failed if it has been stuck too long."""
    upload = _owned(owner, upload_id)
    timeout = {
        MediaUpload.Status.PENDING: PENDING_TIMEOUT,
        MediaUpload.Status.PROCESSING: PROCESSING_TIMEOUT,
    }.get(upload.status)
    if timeout and upload.updated_at < timezone.now() - timeout:
        fail_upload(upload.id, "timed_out")
        upload.refresh_from_db()
    return upload


def banner_url(upload: MediaUpload) -> str | None:
    if upload.status != MediaUpload.Status.READY:
        return None
    return storage.public_url(upload.result_key)


def _delete_quietly(key: str) -> None:
    if not key:
        return
    try:
        storage.delete(key)
    except storage.STORAGE_ERRORS:
        # An R2 lifecycle rule removes stray uploads/ objects; don't fail the caller over cleanup.
        logger.warning("Could not delete R2 object %s", key, exc_info=True)


def fail_upload(upload_id, code: str) -> None:
    upload = MediaUpload.objects.filter(pk=upload_id).first()
    if upload is None or upload.status not in (
        MediaUpload.Status.PENDING,
        MediaUpload.Status.PROCESSING,
    ):
        return
    MediaUpload.objects.filter(pk=upload_id, status=upload.status).update(
        status=MediaUpload.Status.FAILED, error_code=code, updated_at=timezone.now()
    )
    _delete_quietly(upload.source_key)


def process_banner_upload(upload_id) -> None:
    """Convert the uploaded original to a WebP banner. Safe to run more than once.

    Storage errors propagate so the Celery task can retry them.
    """
    upload = MediaUpload.objects.filter(pk=upload_id).first()
    if upload is None or upload.status != MediaUpload.Status.PROCESSING:
        return

    try:
        data = storage.download(upload.source_key, max_bytes=settings.MEDIA_BANNER_MAX_BYTES)
        webp, width, height = images.to_webp_banner(data)
    except storage.ObjectMissing:
        return fail_upload(upload.id, "upload_missing")
    except storage.ObjectTooLarge:
        return fail_upload(upload.id, "file_too_large")
    except images.InvalidImage as exc:
        return fail_upload(upload.id, exc.code)

    result_key = f"banners/{upload.owner_id}/{upload.id.hex}.webp"
    storage.upload(result_key, webp, content_type="image/webp", cache_control=BANNER_CACHE_CONTROL)
    updated = MediaUpload.objects.filter(pk=upload.id, status=MediaUpload.Status.PROCESSING).update(
        status=MediaUpload.Status.READY,
        result_key=result_key,
        width=width,
        height=height,
        bytes=len(webp),
        updated_at=timezone.now(),
    )
    _delete_quietly(upload.source_key)
    if not updated:
        # It timed out while we worked; nothing will ever reference the result.
        _delete_quietly(result_key)


def discard_upload(upload: MediaUpload) -> None:
    MediaUpload.objects.filter(pk=upload.id).update(
        status=MediaUpload.Status.DISCARDED, updated_at=timezone.now()
    )
    _delete_quietly(upload.result_key)
    _delete_quietly(upload.source_key)


def discard_unused_banners(owner) -> None:
    """Remove processed banners the owner never saved to their profile."""
    in_use = storage.key_from_public_url(owner.banner_url)
    unused = MediaUpload.objects.filter(
        owner=owner, kind=MediaUpload.Kind.BANNER, status=MediaUpload.Status.READY
    ).exclude(result_key=in_use or "")
    for upload in unused:
        discard_upload(upload)


def discard_banner_url(owner, url: str) -> None:
    """The owner stopped using an uploaded banner: delete its file."""
    upload = selectors.ready_banner_for_url(owner, url)
    if upload is not None:
        discard_upload(upload)
