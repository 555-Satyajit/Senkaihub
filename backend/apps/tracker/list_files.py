"""Turns a list file from another site or a spreadsheet into entries: title, kind and progress.

The only place that knows file formats. A new source needs its own reader in `read_list` and
nothing else. Files are hostile: nothing from one is logged or stored, and no error repeats it.
"""

import csv
import io
import re
from dataclasses import dataclass, field

from apps.tracker.models import TITLE_MAX
from apps.tracker.selectors import MAX_UNIT
from common.errors import RuleViolation

MAX_BYTES = 5 * 1024 * 1024
MAX_ENTRIES = 5_000
MAX_COLUMNS = 50

# The names spreadsheets usually give these columns, without spaces and punctuation.
TITLE_NAMES = ("title", "name", "series", "seriestitle", "anime", "manga", "animetitle")
# Not "episodes" or "chapters": that is usually how many a series has, and taking it for
# progress would unlock everything.
UNIT_NAMES = (
    "progress",
    "myprogress",
    "episode",
    "chapter",
    "episodeswatched",
    "watchedepisodes",
    "chaptersread",
    "readchapters",
    "watched",
    "read",
    "lastwatched",
    "lastread",
)
KIND_NAMES = ("kind", "type", "mediatype", "format")
KINDS = {
    "anime": {"anime", "tv", "ova", "ona"},
    "manga": {"manga", "manhwa", "manhua"},
}
# What other formats start with. They need a reader of their own first.
OTHER_FORMATS = (b"\x1f\x8b", b"PK", b"%PDF", b"\xd0\xcf\x11\xe0", b"<", b"{", b"[")


@dataclass(frozen=True)
class Columns:
    """Which columns hold what, by position. None while it isn't known."""

    title: int | None = None
    unit: int | None = None
    kind: int | None = None


@dataclass(frozen=True)
class Entry:
    title: str
    kind: str | None  # None when the file says something we don't know
    unit: int | None  # None when it isn't a plain number


@dataclass(frozen=True)
class ListFile:
    column_names: list[str]
    columns: Columns
    entries: list[Entry] = field(default_factory=list)


def _invalid(message: str) -> RuleViolation:
    return RuleViolation("invalid_file", message, field="file")


def _text_of(data: bytes) -> str:
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    try:
        text = data.decode(encoding)
    except UnicodeDecodeError:
        text = "\x00"
    if "\x00" in text:
        raise _invalid("We can't read this file. Save it as a CSV in UTF-8 and try again.")
    return text


def parse_unit(text: str) -> int | None:
    """`12`, `12.0` and `12/24`. Anything else, such as "S2 E5", is not for us to interpret."""
    match = re.fullmatch(r"([0-9]{1,6})(?:\.0+)?(?:\s*/\s*(?:[0-9]{1,6}|\?|-))?", text.strip())
    if match is None or int(match[1]) > MAX_UNIT:
        return None
    return int(match[1])


def _name_key(name: str) -> str:
    return re.sub(r"[\W_]+", "", name.casefold())


def _guess_columns(names: list[str]) -> Columns:
    keys = [_name_key(name) for name in names]

    def first(known: tuple[str, ...]) -> int | None:
        return next((keys.index(name) for name in known if name in keys), None)

    return Columns(title=first(TITLE_NAMES), unit=first(UNIT_NAMES), kind=first(KIND_NAMES))


def _check_columns(columns: Columns, width: int) -> None:
    chosen = [c for c in (columns.title, columns.unit, columns.kind) if c is not None]
    if any(not 0 <= c < width for c in chosen) or len(set(chosen)) != len(chosen):
        raise RuleViolation("invalid_columns", "Pick a different column for each.", field="title")


def _kind_of(text: str, default: str) -> str | None:
    word = _name_key(text)
    if not word:
        return default
    return next((kind for kind, words in KINDS.items() if word in words), None)


def _read_csv(text: str, chosen: Columns | None, default_kind: str) -> ListFile:
    header, _, _ = text.lstrip("\r\n").partition("\n")
    delimiter = max(",;\t", key=header.count)
    rows = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    try:
        names = next((row for row in rows if any(cell.strip() for cell in row)), [])
        if not 2 <= len(names) <= MAX_COLUMNS:
            raise _invalid("The first row must name the columns, such as title and progress.")
        columns = chosen or _guess_columns(names)
        _check_columns(columns, len(names))
        names = [name.strip()[:60] or f"Column {n}" for n, name in enumerate(names, start=1)]

        entries: list[Entry] = []
        for count, row in enumerate((r for r in rows if any(c.strip() for c in r)), start=1):
            if count > MAX_ENTRIES:
                raise RuleViolation(
                    "too_many_entries",
                    f"A list can have at most {MAX_ENTRIES} rows. Split it into parts.",
                    field="file",
                )
            if columns.title is None or columns.unit is None:
                continue  # only counted until the user has picked the columns
            row += [""] * (len(names) - len(row))
            entries.append(
                Entry(
                    title=row[columns.title].strip()[:TITLE_MAX],
                    kind=default_kind
                    if columns.kind is None
                    else _kind_of(row[columns.kind], default_kind),
                    unit=parse_unit(row[columns.unit]),
                )
            )
        if not entries and columns.title is not None and columns.unit is not None:
            raise _invalid("This list is empty.")
    except csv.Error:
        raise _invalid("We can't read this file as a CSV.") from None
    return ListFile(names, columns, entries)


def read_list(data: bytes, *, columns: Columns | None, default_kind: str) -> ListFile:
    """Recognise the file by its contents, never by its name."""
    if not data.strip():
        raise _invalid("This file is empty.")
    if data.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(OTHER_FORMATS):
        raise RuleViolation(
            "unsupported_file",
            "We can't read this kind of file yet. Save your list as a CSV and try again.",
            field="file",
        )
    return _read_csv(_text_of(data), columns, default_kind)
