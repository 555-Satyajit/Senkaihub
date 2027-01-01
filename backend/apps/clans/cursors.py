"""Opaque cursors for keyset pagination: the sort key and id of the last row on a page."""

import base64
from collections.abc import Callable
from datetime import datetime

from common.errors import RuleViolation


def encode_cursor(kind: str, value, row_id: int) -> str:
    """`kind` names the ordering, so a cursor from one can't be used with another."""
    raw = value.isoformat() if isinstance(value, datetime) else str(value)
    return base64.urlsafe_b64encode(f"{kind}|{raw}|{row_id}".encode()).decode("ascii")


def _aware_datetime(raw: str) -> datetime:
    value = datetime.fromisoformat(raw)
    if value.tzinfo is None:
        raise ValueError("naive datetime")
    return value


def _small_int(raw: str) -> int:
    value = int(raw)
    if not 0 <= value < 2**63:
        raise ValueError("out of range")
    return value


def _decode(cursor: str, kind: str, parse: Callable):
    try:
        found, raw, row_id = base64.urlsafe_b64decode(cursor.encode("ascii")).decode().split("|")
        if found != kind:
            raise ValueError("cursor of another ordering")
        return parse(raw), _small_int(row_id)
    except ValueError:  # covers bad base64, bad UTF-8 and the wrong number of parts
        raise RuleViolation("invalid_cursor", "That page link isn't valid.") from None


def decode_time_cursor(cursor: str, kind: str) -> tuple[datetime, int]:
    return _decode(cursor, kind, _aware_datetime)


def decode_count_cursor(cursor: str, kind: str) -> tuple[int, int]:
    return _decode(cursor, kind, _small_int)
