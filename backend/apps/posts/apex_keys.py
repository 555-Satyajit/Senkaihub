"""Valkey key helpers for The Apex (Art Gallery and Hall of Fame).

Kept separate from `apex_services.py` so `selectors.py` can read gallery keys
without introducing a circular import.
"""

from typing import Literal, get_args

GalleryLane = Literal["trending", "top"]
GALLERY_LANES: tuple[GalleryLane, ...] = get_args(GalleryLane)
APEX_GALLERY_CACHE_VER_KEY = "apex:gallery:ver"


def gallery_zset_key(scope: str, lane: GalleryLane) -> str:
    return f"apex:gallery:{scope}:{lane}"


# Changes on every Hall of Fame write; cached results carry the value they were read under.
APEX_HOF_CACHE_VER_KEY = "apex:hof:ver"


def hof_entries_key(period_type: str, period_key: str, scope: str) -> str:
    return f"apex:hof:{period_type}:{period_key}:{scope}"


def hof_periods_key(period_type: str, scope: str) -> str:
    return f"apex:hof:periods:{period_type}:{scope}"


def gallery_built_key(lane: GalleryLane) -> str:
    return f"apex:gallery:meta:built:{lane}"


def gallery_lock_key(lane: GalleryLane) -> str:
    return f"apex:gallery:meta:lock:{lane}"
