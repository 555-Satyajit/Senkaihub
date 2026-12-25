"""Checks that run on a post image's original bytes before it is re-encoded.

A scanner is a callable `(upload, data, image) -> None` added to POST_UPLOAD_SCANNERS. It gets
the original file, because metadata is lost once the image becomes a WebP, plus its own decoded
copy of the image. Celery may run a scanner more than once for the same upload, so anything it
records must be idempotent (e.g. record_signal with a dedupe_key).
"""

import logging
from collections.abc import Callable

from PIL import Image

from apps.media.models import MediaUpload

logger = logging.getLogger(__name__)

Scanner = Callable[[MediaUpload, bytes, Image.Image], None]

# Filled at startup by MediaConfig.ready().
POST_UPLOAD_SCANNERS: list[Scanner] = []


class UploadRejected(Exception):
    """Raised by a scanner to fail the upload; the uploader sees `message`."""

    def __init__(self, code: str, message: str):
        super().__init__(code)
        self.code = code
        self.message = message


class ScannerUnavailable(Exception):
    """Raised by a scanner that must not be skipped when it can't reach a verdict.

    The Celery task retries, then fails the upload with `scan_unavailable`.
    """


def scan_post_upload(upload: MediaUpload, data: bytes, image: Image.Image) -> None:
    """Run every scanner.

    UploadRejected and ScannerUnavailable propagate; any other error only skips that scanner.
    """
    for scanner in POST_UPLOAD_SCANNERS:
        try:
            scanner(upload, data, image.copy())
        except (UploadRejected, ScannerUnavailable):
            raise
        except Exception:
            logger.exception("Scanner %r failed on upload %s; skipping it", scanner, upload.id)
