"""Rejects sexual images with OpenAI's moderation API. Fails closed: no answer, no upload."""

import base64
import logging
from collections.abc import Iterator
from io import BytesIO

import httpx
from django.conf import settings
from PIL import Image

from apps.media.images import flatten, post_size
from apps.media.models import MediaUpload
from apps.media.scanners import ScannerUnavailable, UploadRejected
from apps.moderation.models import IntegritySignal
from apps.moderation.services import record_signal

logger = logging.getLogger(__name__)

MODERATION_URL = "https://api.openai.com/v1/moderations"
MODEL = "omni-moderation-latest"
TIMEOUT_SECONDS = 10
MAX_SIDE = 512
# Longer images are scanned in overlapping tiles, or shrinking them would hide what they show.
MAX_TILE_RATIO = 2
MIN_TILE_LENGTH = 1024


def _tiles(image: Image.Image) -> Iterator[Image.Image]:
    """The image as it will be published, cut along its long side into pieces that overlap by 1/4.

    The overlap keeps anything on a cut whole in one of the tiles.
    """
    image = post_size(flatten(image))
    width, height = image.size
    length = max(MIN_TILE_LENGTH, MAX_TILE_RATIO * min(width, height))
    step = length * 3 // 4
    long_side = max(width, height)
    start = 0
    while True:
        end = min(start + length, long_side)
        yield image.crop((0, start, width, end) if height >= width else (start, 0, end, height))
        if end == long_side:
            return
        start += step


def _data_url(tile: Image.Image) -> str:
    tile.thumbnail((MAX_SIDE, MAX_SIDE))
    out = BytesIO()
    tile.save(out, "JPEG", quality=85)
    return f"data:image/jpeg;base64,{base64.b64encode(out.getvalue()).decode('ascii')}"


def _client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_SECONDS)


def _moderate(client: httpx.Client, tile: Image.Image) -> tuple[list[str], dict[str, float]]:
    """(reject categories the tile was flagged for, every category's score)."""
    response = client.post(
        MODERATION_URL,
        headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
        json={
            "model": MODEL,
            "input": [{"type": "image_url", "image_url": {"url": _data_url(tile)}}],
        },
    )
    response.raise_for_status()
    result = response.json()["results"][0]
    # Indexing, not .get(): an answer without one of our categories is not an all-clear.
    flagged = [c for c in settings.MEDIA_NSFW_REJECT_CATEGORIES if result["categories"][c]]
    return flagged, result["category_scores"]


def _first_flagged(image: Image.Image) -> tuple[list[str], dict[str, float]] | None:
    """The answer for the first flagged tile, or None once every tile is clean."""
    with _client() as client:
        for tile in _tiles(image):
            flagged, scores = _moderate(client, tile)
            if flagged:
                return flagged, scores
    return None


def scan_nsfw(upload: MediaUpload, data: bytes, image: Image.Image) -> None:
    try:
        answer = _first_flagged(image)
    except Exception as exc:
        # Everything counts, not only timeouts and 5xx: scan_post_upload would skip this scanner
        # on any other exception, and a bad key or an odd answer must not let images through.
        logger.warning("NSFW scan of upload %s failed: %r", upload.id, exc)
        raise ScannerUnavailable("nsfw") from exc
    if answer is None:
        return
    flagged, scores = answer
    try:
        record_signal(
            kind=IntegritySignal.Kind.NSFW,
            severity=IntegritySignal.Severity.HIGH,
            upload=upload,
            subject_user=upload.owner,
            details={"flagged": flagged, "scores": scores, "model": MODEL},
            dedupe_key="nsfw",
        )
    except Exception:
        # Losing the evidence must not publish the image: scan_post_upload would skip this scanner.
        logger.exception("Could not record the NSFW signal of upload %s", upload.id)
    raise UploadRejected("nsfw_rejected", "This image isn't allowed on SenkaiHub.")
