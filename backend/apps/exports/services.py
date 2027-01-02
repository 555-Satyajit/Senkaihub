"""Asking for a copy of one's data, building it, and clearing it away."""

import json
import logging
import zipfile
from datetime import timedelta
from tempfile import TemporaryFile
from typing import BinaryIO
from uuid import UUID

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.clans.access import lock_user
from apps.exports import contents
from apps.exports.models import DataExport
from apps.media import storage
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.users.models import User
from common.errors import RuleViolation

logger = logging.getLogger(__name__)

Status = DataExport.Status

EXPORT_EVERY = timedelta(days=1)
LINK_SECONDS = 300
# The task itself gives up earlier (tasks.TIME_LIMIT), so nobody still builds one this old.
LOST_AFTER = timedelta(hours=2)
# Far above what processing makes of a 10 MB upload.
MAX_IMAGE_BYTES = 50 * 1024 * 1024


def request_export(user: User) -> DataExport:
    try:
        storage.private_bucket()
    except storage.PrivateBucketMissing:
        logger.error("No private bucket: nobody can download their data")
        raise RuleViolation(
            "export_unavailable", "Downloads aren't available right now.", status=503
        ) from None
    with transaction.atomic():
        user = lock_user(user)  # so that two requests at once make one
        own = DataExport.objects.filter(user=user)
        if own.filter(status=Status.PENDING).exists():
            raise RuleViolation(
                "export_in_progress", "We're already preparing your download.", status=409
            )
        # One that failed doesn't count.
        since = timezone.now() - EXPORT_EVERY
        if own.filter(status=Status.READY, created_at__gt=since).exists():
            raise RuleViolation(
                "export_too_soon", "You can ask for a download once a day.", status=429
            )
        export = DataExport.objects.create(user=user)
        transaction.on_commit(lambda: _queue(export.pk))
    return export


def _queue(export_id: UUID) -> None:
    from apps.exports.tasks import build_export_task

    try:
        build_export_task.delay(str(export_id))
    except Exception:  # the broker is unreachable
        logger.exception("Could not queue export %s", export_id)
        fail_export(export_id)


def fail_export(export_id: UUID | str) -> None:
    """They can ask again right away. purge_exports removes the file, if there is one."""
    DataExport.objects.filter(pk=export_id, status=Status.PENDING).update(status=Status.FAILED)


def build_export(export_id: UUID | str) -> None:
    """Safe to run again: it writes the same file."""
    wanted = DataExport.objects.filter(pk=export_id, status=Status.PENDING, user__isnull=False)
    export = wanted.select_related("user").first()
    if export is None:
        return
    with TemporaryFile() as file:
        _write_zip(export.user, file)
        size = file.tell()
        file.seek(0)
        storage.upload(
            export.key,
            file,
            content_type="application/zip",
            cache_control="private, no-store",
            private=True,
        )
    now = timezone.now()
    with transaction.atomic():
        # Not if it was given up, or its owner erased, meanwhile. purge_exports takes the file.
        if not wanted.update(
            status=Status.READY,
            size=size,
            expires_at=now + timedelta(days=settings.DATA_EXPORT_DAYS),
        ):
            return
        older = DataExport.objects.filter(user=export.user, status=Status.READY)
        older.exclude(pk=export.pk).update(expires_at=now)
        notify([export.user_id], Notification.Kind.EXPORT_READY, dedupe_key=f"export:{export.pk}")


def _write_zip(user: User, file: BinaryIO) -> None:
    missing = []
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
        for upload in contents.own_images(user).iterator():
            path = contents.image_path(upload)
            try:
                data = storage.download(
                    upload.result_key, max_bytes=MAX_IMAGE_BYTES, private=upload.is_private
                )
            except (storage.ObjectMissing, storage.ObjectTooLarge):
                logger.warning("Left the file of upload %s out of an export", upload.pk)
                missing.append(path)
                continue
            archive.writestr(path, data, zipfile.ZIP_STORED)  # a WebP doesn't get any smaller
        everything = contents.read_everything(user) | {"missing_images": missing}
        archive.writestr(
            "data.json",
            json.dumps(everything, cls=DjangoJSONEncoder, ensure_ascii=False, indent=2),
        )


def purge_exports() -> None:
    """Delete the files nobody may have any more, then their rows. A failed delete is retried the
    next time, because the row stays until then."""
    now = timezone.now()
    DataExport.objects.filter(status=Status.PENDING, created_at__lt=now - LOST_AFTER).update(
        status=Status.FAILED
    )
    finished = Q(status__in=(Status.READY, Status.FAILED))
    over = DataExport.objects.filter(
        Q(status=Status.READY, expires_at__lte=now)
        # Until then the settings page says that it failed.
        | Q(status=Status.FAILED, created_at__lt=now - EXPORT_EVERY)
        | (finished & Q(user__isnull=True))
    )
    _delete(over)


def erase_exports(user: User) -> bool:
    """Delete every copy of an account that is about to be erased. False if one is still there."""
    own = DataExport.objects.filter(user=user)
    own.filter(status=Status.PENDING).update(status=Status.FAILED)  # so that nobody finishes it
    _delete(own.all())
    return not own.exists()


def _delete(exports: QuerySet[DataExport]) -> None:
    for export in exports:
        try:
            storage.delete(export.key, private=True)
        except storage.STORAGE_ERRORS:
            logger.exception("Could not delete the file of export %s", export.pk)
            continue
        export.delete()
