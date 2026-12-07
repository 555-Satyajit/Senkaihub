"""Turns an uploaded image into a profile banner WebP. Pure Pillow: no storage, no database."""

import warnings
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

BANNER_WIDTH = 1600
BANNER_ASPECT = 4  # width / height
MIN_WIDTH, MIN_HEIGHT = 800, 200
# Refuse to decode anything bigger than a 48 MP photo; guards against decompression bombs.
MAX_PIXELS = 48_000_000
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")
WEBP_QUALITY = 80
# Transparent areas are flattened onto the app's background color.
FLATTEN_COLOR = (24, 25, 30)


class InvalidImage(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _open(data: bytes) -> Image.Image:
    try:
        with warnings.catch_warnings():
            # Pillow only warns between its own limit and twice that; treat it as a hard stop.
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data), formats=ALLOWED_FORMATS) as probe:
                if probe.width * probe.height > MAX_PIXELS:
                    raise InvalidImage("image_too_large")
                probe.verify()
            image = Image.open(BytesIO(data), formats=ALLOWED_FORMATS)
            image.load()
    except InvalidImage:
        raise
    except (Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise InvalidImage("image_too_large") from None
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise InvalidImage("invalid_image") from None
    return image


def to_webp_banner(data: bytes) -> tuple[bytes, int, int]:
    """Center-crop to 4:1, shrink to at most 1600 wide, and encode as WebP without EXIF/XMP."""
    image = ImageOps.exif_transpose(_open(data))
    if image.width < MIN_WIDTH or image.height < MIN_HEIGHT:
        raise InvalidImage("image_too_small")

    icc_profile = image.info.get("icc_profile")
    if image.mode in ("RGBA", "LA", "P", "PA"):
        rgba = image.convert("RGBA")
        image = Image.new("RGB", rgba.size, FLATTEN_COLOR)
        image.paste(rgba, mask=rgba.getchannel("A"))
    else:
        image = image.convert("RGB")

    crop_width = min(image.width, image.height * BANNER_ASPECT)
    width = min(BANNER_WIDTH, crop_width)
    height = width // BANNER_ASPECT
    banner = ImageOps.fit(image, (width, height), method=Image.Resampling.LANCZOS)

    out = BytesIO()
    # Only the color profile is kept; EXIF (GPS, camera) and XMP are dropped.
    banner.save(out, "WEBP", quality=WEBP_QUALITY, method=6, icc_profile=icc_profile)
    return out.getvalue(), width, height
