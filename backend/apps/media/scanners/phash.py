"""Perceptual hashes: how an image looks in 64 bits, so a re-uploaded copy can be found.

Survives resizing, recompression, light crops and, through the second hash, mirroring. Close hashes
are a reason to look, never a verdict: the first uploader isn't always the artist.
"""

from PIL import Image, ImageChops, ImageOps

from apps.media.images import flatten
from apps.media.models import MediaUpload

# Fewer set bits than this (in either direction) means blank paper or a plain gradient. Such
# hashes are all close to each other, so they would match unrelated images. Well above
# INTEGRITY_PHASH_MAX_DISTANCE, or two sparse hashes could match with hardly a bit in common.
MIN_SET_BITS = 16
WORKING_SIZE = 512
# How far (of 255) a pixel may be from the paper's shade and still count as paper: JPEG noise.
PAPER_TOLERANCE = 24


def drawn_area(image: Image.Image) -> Image.Image:
    """A small grayscale copy without the empty paper around the drawing.

    Paper gives no bits, so a sketch in the middle of a page would be all paper to the hash and
    look like every other sketch. Only cropped when the four corners have the same shade.
    """
    gray = flatten(image).convert("L")
    gray.thumbnail((WORKING_SIZE, WORKING_SIZE))
    right, bottom = gray.width - 1, gray.height - 1
    corners = [gray.getpixel(at) for at in ((0, 0), (right, 0), (0, bottom), (right, bottom))]
    if max(corners) - min(corners) > PAPER_TOLERANCE:
        return gray
    paper = Image.new("L", gray.size, sum(corners) // 4)
    drawn = ImageChops.difference(gray, paper).point(lambda d: 255 if d > PAPER_TOLERANCE else 0)
    box = drawn.getbbox()
    return gray.crop(box) if box else gray


def dhash64(gray: Image.Image) -> int:
    """One bit per neighbouring pair of a 9x8 copy: is the left pixel brighter?"""
    small = gray.resize((9, 8), Image.Resampling.LANCZOS)
    pixels = small.tobytes()
    bits = 0
    for row in range(8):
        for col in range(8):
            left = row * 9 + col
            bits = bits << 1 | (pixels[left] > pixels[left + 1])
    return bits


def to_signed(value: int) -> int:
    """The same 64 bits as Postgres' signed bigint."""
    return value - (1 << 64) if value >= 1 << 63 else value


def distance(a: int, b: int) -> int:
    """How many of the 64 bits differ. Takes signed or unsigned hashes."""
    return ((a ^ b) & (1 << 64) - 1).bit_count()


def hash_pair(image: Image.Image) -> tuple[int, int] | None:
    """Signed hashes of the image and of its mirror, or None if it is too plain to tell apart."""
    drawing = drawn_area(image)
    normal, mirrored = dhash64(drawing), dhash64(ImageOps.mirror(drawing))
    if min(normal.bit_count(), mirrored.bit_count()) < MIN_SET_BITS:
        return None
    return to_signed(normal), to_signed(mirrored)


def scan_phash(upload: MediaUpload, data: bytes, image: Image.Image) -> None:
    """Store the hashes. Copies are looked for once a post uses the upload (media.duplicates)."""
    if (hashes := hash_pair(image)) is None:
        return
    upload.phash, upload.phash_mirror = hashes
    MediaUpload.objects.filter(pk=upload.pk).update(
        phash=upload.phash, phash_mirror=upload.phash_mirror
    )
