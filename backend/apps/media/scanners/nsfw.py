"""Rejects sexual images with OpenAI's moderation API. Fails closed: no answer, no upload."""

import base64
import logging
from io import BytesIO

import httpx
from django.conf import settings
from PIL import Image

from apps.media.images import flatten
from apps.media.models import MediaUpload
from apps.media.scanners import ScannerUnavailable, UploadRejected
from apps.moderation.models import IntegritySignal
from apps.moderation.services import record_signal

logger = logging.getLogger(__name__)

MODERATION_URL = "https://api.openai.com/v1/moderations"
MODEL = "omni-moderation-latest"
TIMEOUT_SECONDS = 10
MAX_SIDE = 512


def _data_url(image: Image.Image) -> str:
    # Shrinks the scanner's own copy; the published WebPs are encoded from the original.
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    out = BytesIO()
    flatten(image).save(out, "JPEG", quality=85)
    return f"data:image/jpeg;base64,{base64.b64encode(out.getvalue()).decode('ascii')}"


def _client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_SECONDS)


def _moderate(image: Image.Image) -> tuple[list[str], dict[str, float]]:
    """(reject categories the image was flagged for, every category's score)."""
    with _client() as client:
        response = client.post(
            MODERATION_URL,
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": MODEL,
                "input": [{"type": "image_url", "image_url": {"url": _data_url(image)}}],
            },
        )
    response.raise_for_status()
    result = response.json()["results"][0]
    # Indexing, not .get(): an answer without one of our categories is not an all-clear.
    flagged = [c for c in settings.MEDIA_NSFW_REJECT_CATEGORIES if result["categories"][c]]
    return flagged, result["category_scores"]


def scan_nsfw(upload: MediaUpload, data: bytes, image: Image.Image) -> None:
    try:
        flagged, scores = _moderate(image)
    except Exception as exc:
        # Everything counts, not only timeouts and 5xx: scan_post_upload would skip this scanner
        # on any other exception, and a bad key or an odd answer must not let images through.
        logger.warning("NSFW scan of upload %s failed: %r", upload.id, exc)
        raise ScannerUnavailable("nsfw") from exc
    if not flagged:
        return
    record_signal(
        kind=IntegritySignal.Kind.NSFW,
        severity=IntegritySignal.Severity.HIGH,
        upload=upload,
        subject_user=upload.owner,
        details={"flagged": flagged, "scores": scores, "model": MODEL},
        dedupe_key="nsfw",
    )
    raise UploadRejected("nsfw_rejected", "This image isn't allowed on SenkaiHub.")
