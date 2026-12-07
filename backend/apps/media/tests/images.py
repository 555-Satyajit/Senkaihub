"""Builds test images in memory."""

from io import BytesIO

from PIL import Image


def image_bytes(size=(2000, 600), fmt="JPEG", mode="RGB", exif_make: str | None = None) -> bytes:
    image = Image.new(mode, size, "red" if mode != "1" else 1)
    out = BytesIO()
    kwargs = {}
    if exif_make:
        exif = Image.Exif()
        exif[0x010F] = exif_make  # "Make" tag
        kwargs["exif"] = exif.tobytes()
    image.save(out, fmt, **kwargs)
    return out.getvalue()
