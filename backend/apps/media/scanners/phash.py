"""Perceptual hashes: how an image looks in 64 bits, so a re-uploaded copy can be found.

Survives resizing, recompression, light crops and, through the second hash, mirroring. Close hashes
are a reason to look, never a verdict: the first uploader isn't always the artist.
"""

from PIL import Image, ImageOps

from apps.media.images import flatten
from apps.media.models import MediaUpload

# Fewer set bits than this (in either direction) means blank paper or a plain gradient. Such
# hashes are all close to each other, so they would match unrelated images.
MIN_SET_BITS = 6


def dhash64(image: Image.Image) -> int:
    """One bit per neighbouring pair of a 9x8 grayscale copy: is the left pixel brighter?"""
    small = flatten(image).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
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
    normal, mirrored = dhash64(image), dhash64(ImageOps.mirror(image))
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
