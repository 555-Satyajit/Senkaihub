"""Finds the metadata AI image generators leave in a file. Never judges the pixels themselves.

It only catches files nobody stripped, and that is expected. A C2PA manifest alone proves
nothing: cameras and Photoshop sign images too, so only the AI source types count.
"""

import json
import logging

from PIL import Image

from apps.media.models import MediaUpload
from apps.moderation.models import IntegritySignal
from apps.moderation.services import record_signal

logger = logging.getLogger(__name__)

STABLE_DIFFUSION = "Stable Diffusion WebUI"
COMFYUI = "ComfyUI"
NOVELAI = "NovelAI"
UNNAMED = "Unnamed AI generator"

# IPTC digitalSourceType values, in XMP or inside a C2PA manifest. The capital T in the second
# keeps the first from matching it.
GENERATED = "trainedAlgorithmicMedia"
ASSISTED = "compositeWithTrainedAlgorithmicMedia"

EXIF_IFD = 0x8769
IMAGE_DESCRIPTION = 0x010E
USER_COMMENT = 0x9286


def _is_novelai_comment(comment) -> bool:
    try:
        data = json.loads(comment)
    except (TypeError, ValueError, RecursionError):
        return False
    return isinstance(data, dict) and {"steps", "sampler"} <= data.keys()


def _texts(value) -> list[str]:
    """An EXIF value as text. UserComment doesn't say its byte order, so both are tried."""
    if isinstance(value, bytes):
        encodings = ("utf-8", "utf-16-be", "utf-16-le")
        return [value.decode(encoding, errors="ignore") for encoding in encodings]
    return [str(value or "")]


def _exif_evidence(image: Image.Image) -> list[tuple[str, str]]:
    try:
        exif = image.getexif()
        values = {
            "exif:UserComment": exif.get_ifd(EXIF_IFD).get(USER_COMMENT),
            "exif:ImageDescription": exif.get(IMAGE_DESCRIPTION),
        }
    except Exception:  # EXIF can be malformed in many ways; the other evidence still counts
        logger.info("Unreadable EXIF; checked the other metadata only", exc_info=True)
        return []
    return [
        (STABLE_DIFFUSION, source)
        for source, value in values.items()
        if any("Steps:" in text and "Sampler:" in text for text in _texts(value))
    ]


def _has_source_type(name: str, raw: bytes, info: dict) -> bool:
    # PNG text can be compressed, so Pillow's decoded copy is searched as well as the file.
    encoded = name.encode()
    return encoded in raw or any(
        encoded in value if isinstance(value, bytes) else name in value
        for value in info.values()
        if isinstance(value, bytes | str)
    )


def detect_ai_metadata(raw: bytes, image: Image.Image) -> dict | None:
    """`{"generator", "evidence", "assisted"}`, or None if nothing was found.

    `evidence` names where the tags are, never what they say: prompts can be private.
    `assisted` means the file only claims that AI made part of it.
    """
    info = image.info
    found: list[tuple[str, str]] = []
    if "parameters" in info:
        found.append((STABLE_DIFFUSION, "png:parameters"))
    found += [(COMFYUI, f"png:{key}") for key in ("prompt", "workflow") if key in info]
    if NOVELAI in str(info.get("Software", "")):
        found.append((NOVELAI, "png:Software"))
    if _is_novelai_comment(info.get("Comment")):
        found.append((NOVELAI, "png:Comment"))
    found += _exif_evidence(image)
    if _has_source_type(GENERATED, raw, info):
        found.append((UNNAMED, f"iptc:{GENERATED}"))

    assisted = not found
    if _has_source_type(ASSISTED, raw, info):
        found.append((UNNAMED, f"iptc:{ASSISTED}"))
    if not found:
        return None
    return {
        "generator": found[0][0],
        "evidence": [source for _, source in found],
        "assisted": assisted,
    }


def scan_ai_metadata(upload: MediaUpload, data: bytes, image: Image.Image) -> None:
    """Remember what was found and tell the admins. Never rejects the upload."""
    result = detect_ai_metadata(data, image)
    if result is None:
        return
    # Saved first: create_post holds the post because of this field, not because of the signal.
    MediaUpload.objects.filter(pk=upload.pk).update(ai_metadata=result)
    upload.ai_metadata = result
    record_signal(
        kind=IntegritySignal.Kind.AI_METADATA,
        severity=IntegritySignal.Severity.MEDIUM,
        upload=upload,
        subject_user=upload.owner,
        details=result,
        dedupe_key="ai_metadata",
    )
