"""Blocked-term matching for short public text such as usernames.

Seed list only. The moderation app will replace this with the multilingual blocklist; keep the
interface (contains_blocked_term) stable so callers do not change.
"""

from functools import cache
from pathlib import Path

_TERMS_FILE = Path(__file__).parent / "data" / "blocked_terms.txt"
_LEET = str.maketrans("013457@$", "oieastas")


@cache
def _terms() -> frozenset[str]:
    lines = _TERMS_FILE.read_text().splitlines()
    return frozenset(t.strip().lower() for t in lines if t.strip() and not t.startswith("#"))


def normalize(value: str) -> str:
    """Lowercase, undo common digit swaps, and drop separators so 'f_u_c_k' and 'fuck' match."""
    return "".join(ch for ch in value.lower().translate(_LEET) if ch.isalnum())


def contains_blocked_term(value: str) -> bool:
    text = normalize(value)
    return any(term in text for term in _terms())
