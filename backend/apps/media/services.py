import logging
import uuid
from collections.abc import Callable, Collection
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from PIL import Image

from apps.media import images, selectors, storage
from apps.media.models import CLAN_KINDS, MediaUpload
from apps.media.scanners import Scanner, UploadRejected, scan_post_upload
from apps.media.scanners.ai_metadata import detect_ai_metadata
from common.errors import RuleViolation

logger = logging.getLogger(__name__)

ALLOWED_CONTENT_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
UPLOAD_URL_TTL = 300  # seconds the browser has to PUT the file
UPLOADS_PER_HOUR = 20
# An upload that sits in a state longer than this is treated as lost (e.g. no worker running).
PENDING_TIMEOUT = timedelta(minutes=10)
PROCESSING_TIMEOUT = timedelta(minutes=2)
# How long a processed post image, clan image or proof waits to be used before it is deleted.
UNUSED_POST_UPLOAD_TTL = timedelta(hours=24)
# When the hourly job gives up on an unfinished upload nobody asks about any more. Longer than the
# timeouts above, so it never ends one that a slow queue would still finish.
ABANDONED_AFTER = timedelta(hours=1)
IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"
PRIVATE_CACHE_CONTROL = "private, no-store"

ERROR_MESSAGES = {
    "invalid_image": "That file isn't a JPEG, PNG, or WebP image we can read.",
    "image_too_small": f"Use an image at least {images.MIN_WIDTH}×{images.MIN_HEIGHT} pixels.",
    "image_too_large": "That image has too many pixels. Try a smaller one.",
    "file_too_large": "That file is too large.",
    "upload_missing": "The upload didn't reach our storage. Try again.",
    "timed_out": "Processing took too long. Try again.",
    "scan_unavailable": "We couldn't check this image. Try again.",
    "processing_error": "We couldn't process that image. Try again.",
}


CREST_TOO_SMALL = f"Use an image at least {images.MIN_CREST_SIZE}×{images.MIN_CREST_SIZE} pixels."


def error_message(code: str, kind: str = "") -> str:
    if code == "image_too_small" and kind == MediaUpload.Kind.CLAN_CREST:
        return CREST_TOO_SMALL
    return ERROR_MESSAGES.get(code, ERROR_MESSAGES["processing_error"])


def _lock_owner(owner):
    """Lock the owner's row for the rest of the transaction and return it freshly read.

    Quota checks, banner saves, and unused-banner cleanup all take this lock, so none of them
    can act on a count or a saved banner that another request is changing.
    """
    return get_user_model().objects.select_for_update().get(pk=owner.pk)


def _start_upload(
    owner, *, kind: str, content_type: str, size: int, max_bytes: int, per_hour: int
) -> tuple[MediaUpload, str]:
    """Record a pending upload and return it with a presigned URL the browser PUTs the file to."""
    banner_kinds = (MediaUpload.Kind.BANNER, MediaUpload.Kind.CLAN_BANNER)
    noun = "banners" if kind in banner_kinds else "images"
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise RuleViolation("unsupported_type", "Upload a JPEG, PNG, or WebP image.")
    if not 0 < size <= max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise RuleViolation("file_too_large", f"{noun.capitalize()} can be up to {max_mb} MB.")

    with transaction.atomic():
        _lock_owner(owner)
        hour_ago = timezone.now() - timedelta(hours=1)
        if selectors.uploads_started_since(owner, hour_ago, kind) >= per_hour:
            raise RuleViolation(
                "too_many_uploads", f"You've uploaded a lot of {noun}. Try again later.", status=429
            )
        if kind == MediaUpload.Kind.BANNER:
            discard_unused_banners(owner)
        upload_id = uuid.uuid4()
        upload = MediaUpload.objects.create(
            id=upload_id,
            owner=owner,
            kind=kind,
            content_type=content_type,
            bytes=size,
            source_key=f"uploads/{kind}s/{owner.id}/{upload_id.hex}",
        )
    url = storage.presigned_put_url(
        upload.source_key,
        content_type=content_type,
        content_length=size,
        expires_in=UPLOAD_URL_TTL,
        private=upload.is_private,
    )
    return upload, url


def start_banner_upload(owner, *, content_type: str, size: int) -> tuple[MediaUpload, str]:
    return _start_upload(
        owner,
        kind=MediaUpload.Kind.BANNER,
        content_type=content_type,
        size=size,
        max_bytes=settings.MEDIA_BANNER_MAX_BYTES,
        per_hour=UPLOADS_PER_HOUR,
    )


def start_post_upload(owner, *, content_type: str, size: int) -> tuple[MediaUpload, str]:
    return _start_upload(
        owner,
        kind=MediaUpload.Kind.POST,
        content_type=content_type,
        size=size,
        max_bytes=settings.MEDIA_POST_MAX_BYTES,
        per_hour=settings.POST_UPLOADS_PER_HOUR,
    )


def start_proof_upload(owner, *, content_type: str, size: int) -> tuple[MediaUpload, str]:
    """Like a post image, but for the private bucket. Refused when there isn't one."""
    try:
        storage.private_bucket()
    except storage.PrivateBucketMissing:
        logger.error("R2_PRIVATE_BUCKET is unset or public; refusing a proof upload")
        raise RuleViolation(
            "proofs_unavailable", "Proofs can't be uploaded right now. Try again later.", status=503
        ) from None
    return _start_upload(
        owner,
        kind=MediaUpload.Kind.PROOF,
        content_type=content_type,
        size=size,
        max_bytes=settings.MEDIA_PROOF_MAX_BYTES,
        per_hour=settings.PROOF_UPLOADS_PER_HOUR,
    )


def start_clan_upload(owner, *, kind: str, content_type: str, size: int) -> tuple[MediaUpload, str]:
    """For a clan's crest or banner. The clan may not exist yet, so the uploader owns the file."""
    return _start_upload(
        owner,
        kind=kind,
        content_type=content_type,
        size=size,
        max_bytes=settings.MEDIA_BANNER_MAX_BYTES,
        per_hour=UPLOADS_PER_HOUR,
    )


def _owned(owner, upload_id, *kinds: str) -> MediaUpload:
    upload = selectors.upload_for_owner(owner, upload_id, *kinds)
    if upload is None:
        raise RuleViolation("not_found", "Upload not found.", status=404)
    return upload


def confirm_upload(owner, upload_id, *kinds: str) -> MediaUpload:
    """The browser finished its PUT: queue processing. Confirming twice is harmless."""
    upload = _owned(owner, upload_id, *kinds)
    # Only the request that moves the upload out of PENDING queues the task.
    claimed = MediaUpload.objects.filter(pk=upload.id, status=MediaUpload.Status.PENDING).update(
        status=MediaUpload.Status.PROCESSING, updated_at=timezone.now()
    )
    if claimed:
        transaction.on_commit(lambda: _queue_processing(upload.id, upload.kind))
    upload.refresh_from_db()
    return upload


def _queue_processing(upload_id, kind: str) -> None:
    from apps.media.tasks import PROCESS_TASKS

    try:
        PROCESS_TASKS[kind].delay(str(upload_id))
    except Exception:
        # The broker is unreachable. Put the upload back so confirming again queues it.
        logger.exception("Could not queue processing for upload %s", upload_id)
        MediaUpload.objects.filter(pk=upload_id, status=MediaUpload.Status.PROCESSING).update(
            status=MediaUpload.Status.PENDING, updated_at=timezone.now()
        )


def upload_status(owner, upload_id, *kinds: str) -> MediaUpload:
    """The upload's current state; marks it failed if it has been stuck too long."""
    upload = _owned(owner, upload_id, *kinds)
    deadline = None
    if upload.status == MediaUpload.Status.PENDING:
        # Counted from the start: confirming again after a failed dispatch doesn't extend it.
        deadline = upload.created_at + PENDING_TIMEOUT
    elif upload.status == MediaUpload.Status.PROCESSING:
        deadline = upload.updated_at + PROCESSING_TIMEOUT
    if deadline and deadline < timezone.now():
        fail_upload(upload.id, "timed_out")
        upload.refresh_from_db()
    return upload


def failure_message(upload: MediaUpload) -> str | None:
    """What to tell the uploader about a failed upload; None unless it failed."""
    if upload.status != MediaUpload.Status.FAILED:
        return None
    return upload.error_message or error_message(upload.error_code, upload.kind)


def post_image_urls(upload: MediaUpload) -> dict[str, str | None]:
    """The three values a post needs, all None until the upload is ready."""
    ready = upload.status == MediaUpload.Status.READY
    return {
        "image_url": storage.public_url(upload.result_key) if ready else None,
        "thumbnail_url": storage.public_url(upload.thumb_key) if ready else None,
        "blur_data_url": upload.blur_data_url if ready else None,
    }


def claim_post_upload(owner, upload_id) -> MediaUpload:
    """Take the owner's ready post upload for a new post. Each upload can be used once.

    Call it in the transaction that creates the post: the row stays locked until that commits,
    so a second post (or the purge) can't take the same upload, and a rollback frees it.
    """
    return _claim(owner, upload_id, MediaUpload.Kind.POST)


def claim_clan_upload(owner, upload_id, kind: str, *, field: str) -> MediaUpload:
    """Take the owner's ready crest or banner for a clan. Same rules as claim_post_upload."""
    return _claim(owner, upload_id, kind, field=field)


def _claim(owner, upload_id, kind: str, *, field: str | None = None) -> MediaUpload:
    upload = (
        MediaUpload.objects.select_for_update()
        .filter(
            pk=upload_id,
            owner=owner,
            kind=kind,
            status=MediaUpload.Status.READY,
            claimed_at__isnull=True,
        )
        .first()
    )
    if upload is None:
        raise RuleViolation(
            "invalid_image_upload",
            "That image can't be used. Upload it again and retry.",
            field=field,
        )
    upload.claimed_at = timezone.now()
    upload.save(update_fields=["claimed_at", "updated_at"])
    return upload


def claim_proof_uploads(owner, upload_ids: Collection[UUID]) -> list[MediaUpload]:
    """Take the owner's ready proof uploads for one proof. Same rules as claim_post_upload."""
    uploads = list(
        MediaUpload.objects.select_for_update()
        .filter(
            pk__in=upload_ids,
            owner=owner,
            kind=MediaUpload.Kind.PROOF,
            status=MediaUpload.Status.READY,
            claimed_at__isnull=True,
        )
        .order_by("pk")
    )
    if len(uploads) != len(set(upload_ids)):
        raise RuleViolation(
            "invalid_proof_upload", "One of those images can't be used. Upload it again and retry."
        )
    now = timezone.now()
    MediaUpload.objects.filter(pk__in=[u.pk for u in uploads]).update(
        claimed_at=now, updated_at=now
    )
    return uploads


def discard_proof_uploads(uploads: Collection[MediaUpload]) -> None:
    """A proof was rejected or its post is gone: delete its files once that commits."""
    _discard([upload for upload in uploads if upload.kind == MediaUpload.Kind.PROOF])


def discard_clan_uploads(uploads: Collection[MediaUpload]) -> None:
    """A clan replaced or removed these images: delete their files once that commits."""
    _discard([upload for upload in uploads if upload.kind in CLAN_KINDS])


def result_url(upload: MediaUpload) -> str | None:
    """Where a banner or a clan image is served from; None until it is ready."""
    if upload.status != MediaUpload.Status.READY:
        return None
    return storage.public_url(upload.result_key)


def _delete_quietly(key: str, *, private: bool = False) -> bool:
    """Delete an R2 object; returns whether it is gone. Never fails the caller over cleanup."""
    if not key:
        return True
    try:
        storage.delete(key, private=private)
    except storage.STORAGE_ERRORS:
        logger.warning("Could not delete R2 object %s", key, exc_info=True)
        return False
    return True


def fail_upload(upload_id, code: str, message: str = "") -> None:
    upload = MediaUpload.objects.filter(pk=upload_id).first()
    if upload is None or upload.status not in (
        MediaUpload.Status.PENDING,
        MediaUpload.Status.PROCESSING,
    ):
        return
    failed = MediaUpload.objects.filter(pk=upload_id, status=upload.status).update(
        status=MediaUpload.Status.FAILED,
        error_code=code[:50],
        error_message=message[:300],
        updated_at=timezone.now(),
    )
    if not failed:
        return  # it moved on meanwhile, so its files may be in use
    # Read again: a worker may have recorded result files since the first read.
    upload.refresh_from_db()
    _delete_source(upload)
    _delete_results(upload)


def _upload_webp(key: str, data: bytes, *, private: bool = False) -> None:
    cache_control = PRIVATE_CACHE_CONTROL if private else IMMUTABLE_CACHE_CONTROL
    storage.upload(
        key, data, content_type="image/webp", cache_control=cache_control, private=private
    )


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
    _upload_webp(result_key, webp)
    updated = MediaUpload.objects.filter(pk=upload.id, status=MediaUpload.Status.PROCESSING).update(
        status=MediaUpload.Status.READY,
        result_key=result_key,
        width=width,
        height=height,
        bytes=len(webp),
        updated_at=timezone.now(),
    )
    _delete_source(upload)
    # Lost the race: it timed out, or another delivery of this task already finished it. The
    # key is the same for every delivery, so keep the file if a row still points at it.
    if not updated and not MediaUpload.objects.filter(result_key=result_key).exists():
        _delete_quietly(result_key)


def process_post_upload(upload_id) -> None:
    """Scan the original, then convert it to the post's WebPs. Safe to run more than once.

    Storage errors and ScannerUnavailable propagate so the Celery task can retry them.
    """
    _process_image(
        upload_id, folder="posts", max_bytes=settings.MEDIA_POST_MAX_BYTES, scan=scan_post_upload
    )


def process_clan_upload(upload_id) -> None:
    """Scan a crest or banner for NSFW content, then convert it. Same terms as a post image."""
    _process_image(
        upload_id,
        folder="clans",
        max_bytes=settings.MEDIA_BANNER_MAX_BYTES,
        scan=_scan_clan_image,
        encode=_encode_clan_image,
    )


def _scan_clan_image(upload: MediaUpload, data: bytes, image: Image.Image) -> None:
    # Not scan_post_upload: AI tags and copies only matter for posts.
    if settings.MEDIA_NSFW_SCAN_ENABLED:
        # Imported late: the scanner needs the moderation app's models.
        from apps.media.scanners.nsfw import scan_nsfw

        scan_nsfw(upload, data, image)


def _encode_clan_image(upload: MediaUpload, data: bytes, image: Image.Image) -> images.PostImages:
    if upload.kind == MediaUpload.Kind.CLAN_CREST:
        return images.encode_clan_crest(image)
    return images.PostImages(*images.to_webp_banner(data))


def process_proof_upload(upload_id) -> None:
    """Convert a proof image inside the private bucket, on the same terms as a post image.

    Only its AI tags are read, for the admin who reviews it. It is never sent to another service
    or compared with other people's images.
    """
    _process_image(
        upload_id, folder="proofs", max_bytes=settings.MEDIA_PROOF_MAX_BYTES, scan=_note_ai_metadata
    )


def _note_ai_metadata(upload: MediaUpload, data: bytes, image: Image.Image) -> None:
    if found := detect_ai_metadata(data, image):
        MediaUpload.objects.filter(pk=upload.pk).update(ai_metadata=found)


Encoder = Callable[[MediaUpload, bytes, Image.Image], images.PostImages]


def _encode_post_image(upload: MediaUpload, data: bytes, image: Image.Image) -> images.PostImages:
    return images.encode_post(image)


def _process_image(
    upload_id,
    *,
    folder: str,
    max_bytes: int,
    scan: Scanner,
    encode: Encoder = _encode_post_image,
) -> None:
    upload = MediaUpload.objects.filter(pk=upload_id).first()
    if upload is None or upload.status != MediaUpload.Status.PROCESSING:
        return

    try:
        data = storage.download(upload.source_key, max_bytes=max_bytes, private=upload.is_private)
        image = images.open_image(data)
        scan(upload, data, image)
        result = encode(upload, data, image)
    except storage.ObjectMissing:
        return fail_upload(upload.id, "upload_missing")
    except storage.ObjectTooLarge:
        return fail_upload(upload.id, "file_too_large")
    except images.InvalidImage as exc:
        return fail_upload(upload.id, exc.code)
    except UploadRejected as exc:
        return fail_upload(upload.id, exc.code, exc.message)

    result_key = f"{folder}/{upload.owner_id}/{upload.id.hex}.webp"
    thumb_key = f"{folder}/{upload.owner_id}/{upload.id.hex}_thumb.webp" if result.thumb else ""
    row = MediaUpload.objects.filter(pk=upload.id)
    processing = row.filter(status=MediaUpload.Status.PROCESSING)
    # Recorded before anything is written, so whatever fails from here on can be cleaned up.
    if not processing.update(result_key=result_key, thumb_key=thumb_key):
        return
    # Every delivery of this task writes the same files, so an R2 error here deletes nothing:
    # another delivery may be about to publish them. A retry overwrites them, and once retries run
    # out fail_upload deletes them, when the upload can no longer become ready.
    _upload_webp(result_key, result.full, private=upload.is_private)
    if result.thumb:
        _upload_webp(thumb_key, result.thumb, private=upload.is_private)
    updated = processing.update(
        status=MediaUpload.Status.READY,
        blur_data_url=result.blur_data_url,
        width=result.width,
        height=result.height,
        bytes=len(result.full),
        updated_at=timezone.now(),
    )
    _delete_source(upload)
    if not updated and not row.filter(status=MediaUpload.Status.READY).exists():
        # It failed meanwhile, and that cleanup may have run before these files were written.
        row.update(result_key=result_key, thumb_key=thumb_key)
        upload.result_key, upload.thumb_key = result_key, thumb_key
        _delete_results(upload)


def _discard(uploads: list[MediaUpload]) -> None:
    """Mark uploads discarded now and delete their files once that commits.

    A discarded row keeps its keys until the files are really gone, so a failed delete is retried
    by purge_leftover_files instead of leaking the file.
    """
    if not uploads:
        return
    MediaUpload.objects.filter(pk__in=[u.pk for u in uploads]).update(
        status=MediaUpload.Status.DISCARDED, updated_at=timezone.now()
    )

    def delete_files():
        for upload in uploads:
            _delete_source(upload)
            _delete_results(upload)

    transaction.on_commit(delete_files)


# Uploads that will never be used again, so their result files can go.
DEAD_STATUSES = (MediaUpload.Status.DISCARDED, MediaUpload.Status.FAILED)


def _delete_source(upload: MediaUpload) -> None:
    """Delete the original of an upload that is done. Its key stays until the file is gone."""
    if upload.source_key and _delete_quietly(upload.source_key, private=upload.is_private):
        MediaUpload.objects.filter(pk=upload.pk).update(source_key="")


def _delete_results(upload: MediaUpload) -> None:
    """Delete a dead upload's files. A key stays on the row until its file is really gone."""
    row = MediaUpload.objects.filter(pk=upload.pk, status__in=DEAD_STATUSES)
    if upload.result_key and _delete_quietly(upload.result_key, private=upload.is_private):
        row.update(result_key="")
    if upload.thumb_key and _delete_quietly(upload.thumb_key, private=upload.is_private):
        row.update(thumb_key="")


def purge_leftover_files() -> None:
    """Retry failed deletes: originals of finished uploads, and every file of dead ones."""
    dead = Q(status__in=DEAD_STATUSES)
    finished = dead | Q(status=MediaUpload.Status.READY)
    leftovers = MediaUpload.objects.filter(
        (finished & ~Q(source_key="")) | (dead & ~Q(result_key="", thumb_key=""))
    )
    fields = ("pk", "kind", "status", "source_key", "result_key", "thumb_key")
    for upload in leftovers.only(*fields).iterator():
        _delete_source(upload)
        if upload.status in DEAD_STATUSES:
            _delete_results(upload)


def erase_uploads(owner) -> bool:
    """Delete every file of an account that is about to be erased. False if one is still there.

    The rows keep the keys of the files that are left, so call it again until it says True, and
    only then delete the owner. Nothing may run in a transaction here: a file can't be rolled back.
    """
    own = MediaUpload.objects.filter(owner=owner)
    own.exclude(status__in=DEAD_STATUSES).update(
        status=MediaUpload.Status.DISCARDED, updated_at=timezone.now()
    )
    for upload in own.exclude(source_key="", result_key="", thumb_key=""):
        _delete_source(upload)
        _delete_results(upload)
    return not own.exclude(source_key="", result_key="", thumb_key="").exists()


def copy_for_clan(upload: MediaUpload) -> MediaUpload:
    """A copy of a clan's image that belongs to nobody, for when its uploader is erased.

    The address of the original has the uploader's id in it. Raises like storage.download.
    """
    data = storage.download(upload.result_key, max_bytes=2 * settings.MEDIA_BANNER_MAX_BYTES)
    # Recorded first, so that a copy nobody gets to use is found and deleted (fail_abandoned).
    copy = MediaUpload.objects.create(
        owner=None,
        kind=upload.kind,
        status=MediaUpload.Status.PROCESSING,
        content_type=upload.content_type,
        result_key=f"clans/{uuid.uuid4().hex}.webp",
        blur_data_url=upload.blur_data_url,
        width=upload.width,
        height=upload.height,
        bytes=upload.bytes,
    )
    _upload_webp(copy.result_key, data)
    return copy


def use_copy(copy: MediaUpload) -> None:
    """Call it in the transaction that gives the copy to the clan."""
    now = timezone.now()
    copy.status, copy.claimed_at = MediaUpload.Status.READY, now
    copy.save(update_fields=["status", "claimed_at", "updated_at"])


def fail_abandoned_uploads() -> None:
    """Time out uploads that were never confirmed, or whose worker died, and delete their files.

    A status request does the same, but nobody sends one once the tab is closed.
    """
    before = timezone.now() - ABANDONED_AFTER
    abandoned = MediaUpload.objects.filter(
        Q(status=MediaUpload.Status.PENDING, created_at__lt=before)
        | Q(status=MediaUpload.Status.PROCESSING, updated_at__lt=before)
    )
    for upload_id in list(abandoned.values_list("pk", flat=True)):
        fail_upload(upload_id, "timed_out")


def delete_files_of_deleted_proof_upload(sender, instance: MediaUpload, **kwargs) -> None:
    """The row is going, most likely with its owner's account, so its private files go too.

    There is no row left to retry from: this is tried once.
    """
    if instance.kind != MediaUpload.Kind.PROOF:
        return
    keys = (instance.source_key, instance.result_key, instance.thumb_key)
    transaction.on_commit(lambda: [_delete_quietly(key, private=True) for key in keys])


def discard_unused_post_uploads() -> None:
    """Discard processed post and clan images and proofs nobody used in UNUSED_POST_UPLOAD_TTL."""
    with transaction.atomic():
        unused = MediaUpload.objects.select_for_update().filter(
            kind__in=(MediaUpload.Kind.POST, MediaUpload.Kind.PROOF, *CLAN_KINDS),
            status=MediaUpload.Status.READY,
            claimed_at__isnull=True,
            created_at__lt=timezone.now() - UNUSED_POST_UPLOAD_TTL,
        )
        _discard(list(unused))


def discard_unused_banners(owner) -> None:
    """Remove processed banners the owner never saved to their profile."""
    with transaction.atomic():
        in_use = storage.key_from_public_url(_lock_owner(owner).banner_url)
        unused = MediaUpload.objects.filter(
            owner=owner, kind=MediaUpload.Kind.BANNER, status=MediaUpload.Status.READY
        ).exclude(result_key=in_use or "")
        _discard(list(unused))


def discard_banner_url(owner, url: str) -> None:
    """The owner stopped using an uploaded banner: delete its file."""
    with transaction.atomic():
        if _lock_owner(owner).banner_url == url:
            return  # chosen again since
        upload = selectors.ready_banner_for_url(owner, url)
        if upload is not None:
            _discard([upload])
