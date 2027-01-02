"""Turns uploaded images into banner and post WebPs. Pure Pillow: no storage, no database."""

import base64
import warnings
from dataclasses import dataclass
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
            if image.mode.startswith("I;16"):
                # 16-bit grayscale (manga scans): Pillow would clip it to white and can't resize it.
                image = image.convert("I").point(lambda value: value * (1 / 256)).convert("L")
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


def flatten(image: Image.Image) -> Image.Image:
    """An RGB copy, with any transparency placed on the app's background color."""
    if image.mode not in ("RGBA", "LA", "P", "PA"):
        return image.convert("RGB")
    rgba = image.convert("RGBA")
    flat = Image.new("RGB", rgba.size, FLATTEN_COLOR)
    flat.paste(rgba, mask=rgba.getchannel("A"))
    return flat


def to_webp_banner(data: bytes) -> tuple[bytes, int, int]:
    """Center-crop to 4:1, shrink to at most 1600 wide, and encode as WebP without EXIF/XMP."""
    image = open_image(data)
    if image.width < MIN_WIDTH or image.height < MIN_HEIGHT:
        raise InvalidImage("image_too_small")

    image, icc_profile = _rgb_profile(image)
    image = flatten(image)

    crop_width = min(image.width, image.height * BANNER_ASPECT)
    width = min(BANNER_WIDTH, crop_width)
    height = width // BANNER_ASPECT
    banner = ImageOps.fit(image, (width, height), method=Image.Resampling.LANCZOS)

    out = BytesIO()
    # Only the color profile is kept; EXIF (GPS, camera) and XMP are dropped.
    banner.save(out, "WEBP", quality=WEBP_QUALITY, method=6, icc_profile=icc_profile)
    return out.getvalue(), width, height


CREST_SIZE = 512
MIN_CREST_SIZE = 256


def encode_clan_crest(image: Image.Image) -> "PostImages":
    """Center-crop to a square and encode as a 512×512 WebP without EXIF/XMP."""
    if min(image.size) < MIN_CREST_SIZE:
        raise InvalidImage("image_too_small")
    image, icc_profile = _rgb_profile(image)
    size = (CREST_SIZE, CREST_SIZE)
    crest = ImageOps.fit(flatten(image), size, method=Image.Resampling.LANCZOS)
    return PostImages(_webp(crest, WEBP_QUALITY, icc_profile), CREST_SIZE, CREST_SIZE)


def _as_srgb(image: Image.Image) -> Image.Image:
    """The same colours without a profile: pixels are converted to sRGB, which needs none."""
    icc_profile = image.info.get("icc_profile")
    if not icc_profile:
        return image
    try:
        profile = ImageCms.ImageCmsProfile(BytesIO(icc_profile))
        srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
        return ImageCms.profileToProfile(image, profile, srgb, outputMode=image.mode) or image
    except (ImageCms.PyCMSError, OSError, ValueError):
        return image


def encode_anonymous(data: bytes) -> bytes:
    """A processed post image as a new WebP that carries nothing but pixels.

    A colour profile can name the device or program it came from, so it goes too.
    """
    image = _as_srgb(open_image(data))
    image = image.convert("RGBA" if image.has_transparency_data else "RGB")
    return _webp(image, 90)


POST_IMAGE_WIDTH = 1600
POST_THUMB_WIDTH = 480
BLUR_SIZE = 16


# The largest side the WebP format can store.
WEBP_MAX_SIDE = 16383


@dataclass(frozen=True)
class PostImages:
    """What an upload becomes. Clan images have only the full one."""

    full: bytes
    width: int
    height: int
    thumb: bytes | None = None
    blur_data_url: str = ""


def _shrink(image: Image.Image, max_width: int) -> Image.Image:
    """Scale down to max_width; very tall images shrink further, to a height WebP can store."""
    scale = min(1, max_width / image.width, WEBP_MAX_SIDE / image.height)
    if scale == 1:
        return image
    size = (max(1, int(image.width * scale)), max(1, int(image.height * scale)))
    return image.resize(size, Image.Resampling.LANCZOS)


def post_size(image: Image.Image) -> Image.Image:
    """The image at the size a post publishes it."""
    return _shrink(image, POST_IMAGE_WIDTH)


def _webp(image: Image.Image, quality: int, icc_profile: bytes | None = None) -> bytes:
    """Encode without EXIF (GPS, camera) or XMP; only the color profile is kept."""
    out = BytesIO()
    image.save(out, "WEBP", quality=quality, method=4, icc_profile=icc_profile)
    return out.getvalue()


def encode_post(image: Image.Image) -> PostImages:
    """Full-size (<=1600px) and thumbnail (<=480px) WebPs plus an inline 16px blur placeholder.

    Unlike banners, transparency is kept.
    """
    image, icc_profile = _rgb_profile(image)
    image = image.convert("RGBA" if image.has_transparency_data else "RGB")
    full = post_size(image)
    blur = image.copy()
    blur.thumbnail((BLUR_SIZE, BLUR_SIZE), Image.Resampling.LANCZOS)
    return PostImages(
        full=_webp(full, 85, icc_profile),
        width=full.width,
        height=full.height,
        thumb=_webp(_shrink(image, POST_THUMB_WIDTH), 80, icc_profile),
        blur_data_url=f"data:image/webp;base64,{base64.b64encode(_webp(blur, 60)).decode('ascii')}",
    )


@dataclass(frozen=True)
class SeriesArt:
    """Processed WebP cover/banner for Chronicles plus its inline blur and dominant hex color."""

    webp: bytes
    width: int
    height: int
    blur_data_url: str
    accent_color: str


def _dominant_hex(thumb_rgb: Image.Image) -> str:
    """Pick a vibrant #RRGGBB color from a tiny RGB thumbnail, falling back to mean."""
    raw_pixels = getattr(thumb_rgb, "get_flattened_data", thumb_rgb.getdata)()
    pixels = list(raw_pixels)
    if not pixels:
        return "#18191e"
    # Prefer saturated, mid-brightness pixels so dark borders don't wash out the accent glow.
    best_r, best_g, best_b, best_weight = 0.0, 0.0, 0.0, 0.0
    sum_r, sum_g, sum_b = 0, 0, 0
    for r, g, b in pixels:
        sum_r += r
        sum_g += g
        sum_b += b
        hi, lo = max(r, g, b), min(r, g, b)
        sat = (hi - lo) / 255.0
        lum = (hi + lo) / 510.0
        if sat >= 0.25 and 0.15 <= lum <= 0.85:
            w = sat * (1.0 - abs(lum - 0.5))
            best_r += r * w
            best_g += g * w
            best_b += b * w
            best_weight += w
    if best_weight > 0:
        r_out = round(best_r / best_weight)
        g_out = round(best_g / best_weight)
        b_out = round(best_b / best_weight)
    else:
        n = len(pixels)
        r_out, g_out, b_out = round(sum_r / n), round(sum_g / n), round(sum_b / n)
    return f"#{r_out:02x}{g_out:02x}{b_out:02x}"


def encode_series_art(data: bytes, *, max_width: int = POST_THUMB_WIDTH) -> SeriesArt:
    """Decode, resize, and encode a Chronicles poster/banner as WebP with blur + accent hex."""
    image = open_image(data)
    image, icc_profile = _rgb_profile(image)
    rgb = flatten(image)
    resized = _shrink(rgb, max_width)
    blur = resized.copy()
    blur.thumbnail((BLUR_SIZE, BLUR_SIZE), Image.Resampling.LANCZOS)
    return SeriesArt(
        webp=_webp(resized, WEBP_QUALITY, icc_profile),
        width=resized.width,
        height=resized.height,
        blur_data_url=f"data:image/webp;base64,{base64.b64encode(_webp(blur, 60)).decode('ascii')}",
        accent_color=_dominant_hex(blur),
    )
