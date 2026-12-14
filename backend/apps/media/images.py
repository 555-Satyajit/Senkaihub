"""Turns an uploaded image into a profile banner WebP. Pure Pillow: no storage, no database."""

import warnings
from io import BytesIO

from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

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


def open_image(data: bytes) -> Image.Image:
    """Decode the image and apply its EXIF orientation."""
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
            # Orientation reads EXIF, which can be as malformed as the rest of the file.
            image = ImageOps.exif_transpose(image)
    except InvalidImage:
        raise
    except (Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise InvalidImage("image_too_large") from None
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise InvalidImage("invalid_image") from None
    return image


def _rgb_profile(image: Image.Image) -> tuple[Image.Image, bytes | None]:
    """The image with the ICC profile that will describe its pixels once they are RGB.

    CMYK pixels are converted to sRGB through their own profile. A profile that can't describe
    RGB output (grayscale, unreadable) is dropped rather than attached to the wrong pixels.
    """
    icc_profile = image.info.get("icc_profile")
    if not icc_profile:
        return image, None
    try:
        profile = ImageCms.ImageCmsProfile(BytesIO(icc_profile))
        if image.mode == "CMYK":
            srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
            return ImageCms.profileToProfile(image, profile, srgb, outputMode="RGB"), srgb.tobytes()
        if profile.profile.xcolor_space.strip() == "RGB":
            return image, icc_profile
    except (ImageCms.PyCMSError, OSError, ValueError):
        pass
    return image, None


def to_webp_banner(data: bytes) -> tuple[bytes, int, int]:
    """Center-crop to 4:1, shrink to at most 1600 wide, and encode as WebP without EXIF/XMP."""
    image = open_image(data)
    if image.width < MIN_WIDTH or image.height < MIN_HEIGHT:
        raise InvalidImage("image_too_small")

    image, icc_profile = _rgb_profile(image)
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


POST_IMAGE_WIDTH = 1600
POST_THUMB_WIDTH = 480
BLUR_SIZE = 16


def _webp(image: Image.Image, max_width: int, quality: int) -> bytes:
    if image.width > max_width:
        height = max(1, image.height * max_width // image.width)
        image = image.resize((max_width, height), Image.Resampling.LANCZOS)
    out = BytesIO()
    image.save(out, "WEBP", quality=quality, method=4)
    return out.getvalue()


def to_post_webps(data: bytes) -> tuple[bytes, bytes, bytes]:
    """Full-size (≤1600px) and thumbnail (≤480px) WebPs plus a 16px blur placeholder.

    Uses the same decoder guards as banners (format allowlist, pixel cap, bomb check).
    EXIF (GPS, camera) is dropped because it is never passed to save().
    """
    image = open_image(data)
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
    blur = image.copy()
    blur.thumbnail((BLUR_SIZE, BLUR_SIZE), Image.Resampling.LANCZOS)
    return (
        _webp(image, POST_IMAGE_WIDTH, 85),
        _webp(image, POST_THUMB_WIDTH, 80),
        _webp(blur, BLUR_SIZE, 60),
    )
