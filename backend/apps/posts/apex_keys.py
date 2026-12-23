"""Valkey key helpers for The Apex Art Gallery.

Kept separate from `apex_services.py` so `selectors.py` can read gallery keys
without introducing a circular import.
"""

from typing import Literal, get_args

GalleryLane = Literal["trending", "top"]
GALLERY_LANES: tuple[GalleryLane, ...] = get_args(GalleryLane)


def gallery_zset_key(scope: str, lane: GalleryLane) -> str:
    return f"apex:gallery:{scope}:{lane}"


def gallery_built_key(lane: GalleryLane) -> str:
    return f"apex:gallery:meta:built:{lane}"


def gallery_lock_key(lane: GalleryLane) -> str:
    return f"apex:gallery:meta:lock:{lane}"
