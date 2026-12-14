from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageCms, ImageOps

from apps.media.images import MAX_PIXELS, InvalidImage, open_image, to_webp_banner
from apps.media.tests.images import image_bytes, png_declaring


def _open(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data))


def _with_profile(image: Image.Image, profile: bytes) -> bytes:
    out = BytesIO()
    image.save(out, "JPEG", icc_profile=profile)
    return out.getvalue()


def _srgb() -> bytes:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def _description(profile: bytes) -> str:
    # Generated profiles embed their creation time, so compare what they are, not their bytes.
    return ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(BytesIO(profile)))


# Pillow can't build a CMYK profile, so this test needs one from the system (Ghostscript's).
CMYK_PROFILE = Path("/usr/share/color/icc/ghostscript/default_cmyk.icc")


def test_converts_large_photo_to_1600x400_webp_without_exif():
    data, width, height = to_webp_banner(image_bytes((2000, 600), exif_make="SpyCam 3000"))
    out = _open(data)
    assert out.format == "WEBP"
    assert (width, height) == out.size == (1600, 400)
    assert "exif" not in out.info
    assert b"SpyCam" not in data


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        ((1000, 250), (1000, 250)),  # already 4:1 and small: never upscaled
        ((1000, 1000), (1000, 250)),  # square: center-cropped
        ((4000, 500), (1600, 400)),  # very wide: cropped, then shrunk
    ],
)
def test_crops_to_four_to_one(size, expected):
    _, width, height = to_webp_banner(image_bytes(size))
    assert (width, height) == expected


def test_flattens_transparent_png():
    data, _, _ = to_webp_banner(image_bytes((1600, 400), fmt="PNG", mode="RGBA"))
    assert _open(data).mode == "RGB"


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (image_bytes((700, 700)), "image_too_small"),
        (image_bytes((1600, 400), fmt="GIF", mode="P"), "invalid_image"),
        (b"definitely not an image", "invalid_image"),
        (image_bytes((10_000, 10_000), fmt="PNG", mode="1"), "image_too_large"),
    ],
)
def test_rejects_bad_images(data, code):
    with pytest.raises(InvalidImage) as exc:
        to_webp_banner(data)
    assert exc.value.code == code


def test_open_image_rejects_oversized_header_before_decoding():
    # 8000x6001 is just over 48 MP and under Pillow's own bomb limit. The file holds no real
    # pixels, so "image_too_large" (not "invalid_image") proves the size check ran first.
    assert MAX_PIXELS < 8000 * 6001
    with pytest.raises(InvalidImage) as exc:
        open_image(png_declaring(8000, 6001))
    assert exc.value.code == "image_too_large"


def test_malformed_exif_is_an_invalid_image(monkeypatch):
    def broken_exif(image):
        raise SyntaxError("not a TIFF file")

    monkeypatch.setattr(ImageOps, "exif_transpose", broken_exif)
    with pytest.raises(InvalidImage) as exc:
        to_webp_banner(image_bytes())
    assert exc.value.code == "invalid_image"


def test_keeps_rgb_color_profile():
    profile = _srgb()
    data, _, _ = to_webp_banner(_with_profile(Image.new("RGB", (1600, 400), "red"), profile))
    assert _open(data).info["icc_profile"] == profile


def test_drops_profile_that_does_not_describe_rgb():
    # A CMYK image tagged with an RGB profile can't be converted through it.
    data, _, _ = to_webp_banner(_with_profile(Image.new("CMYK", (1600, 400)), _srgb()))
    assert not _open(data).info.get("icc_profile")


@pytest.mark.skipif(not CMYK_PROFILE.exists(), reason="no CMYK ICC profile installed")
def test_converts_cmyk_through_its_profile_to_srgb():
    image = Image.new("CMYK", (1600, 400), (0, 255, 255, 0))  # pure magenta + yellow: red
    data, _, _ = to_webp_banner(_with_profile(image, CMYK_PROFILE.read_bytes()))
    out = _open(data)
    assert _description(out.info["icc_profile"]) == _description(_srgb())
    red, green, blue = out.convert("RGB").getpixel((800, 200))
    assert red > 180 and green < 80 and blue < 80
