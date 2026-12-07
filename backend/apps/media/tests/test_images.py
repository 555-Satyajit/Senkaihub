from io import BytesIO

import pytest
from PIL import Image

from apps.media.images import InvalidImage, to_webp_banner
from apps.media.tests.images import image_bytes


def _open(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data))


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
