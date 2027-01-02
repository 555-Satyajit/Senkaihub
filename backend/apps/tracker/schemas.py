from datetime import date, datetime
from typing import Annotated, Literal

from ninja import Field, Schema

from apps.tracker.list_files import MAX_ENTRIES
from apps.tracker.selectors import MAX_ID

SeriesKindName = Literal["anime", "manga", "manhwa", "manhua"]
SeriesStatusName = Literal["airing", "upcoming", "finished", "hiatus", "unknown"]


class SeriesOut(Schema):
    id: int
    title: str
    title_native: str
    kind: SeriesKindName
    subtype: str = ""
    status: SeriesStatusName = "unknown"
    genres: list[str] = Field(default_factory=list)
    popularity_rank: int | None = None
    poster_url: str = ""
    blur_data_url: str = ""
    accent_color: str = ""
    total_units: int | None  # null when unknown or still running
    total_confirmed: bool  # only a confirmed total limits progress


class SeriesRelationOut(Schema):
    role: str
    series: SeriesOut


class SeriesDetailOut(SeriesOut):
    synopsis: str = ""
    start_date: date | None = None
    banner_url: str = ""
    youtube_trailer_id: str = ""
    seasons: list[SeriesOut] = Field(default_factory=list)
    relations: list[SeriesRelationOut] = Field(default_factory=list)


class SeriesPageOut(Schema):
    items: list[SeriesOut]
    next_cursor: str | None


class ProgressOut(Schema):
    series: SeriesOut
    unit: int
    source: Literal["self", "file"]
    updated_at: datetime


class ProgressIn(Schema):
    unit: Annotated[int, Field(ge=0)]


class ListColumnsIn(Schema):
    """Which columns of a spreadsheet hold what, counted from 0. Without a title and a unit column
    the usual names are recognised."""

    title: int | None = None
    unit: int | None = None
    kind: int | None = None
    # For rows that don't say what they are.
    default_kind: SeriesKindName = "anime"


class ListColumnsOut(Schema):
    title: int | None
    unit: int | None
    kind: int | None


class ListMatchOut(Schema):
    series: SeriesOut
    unit: int
    current_unit: int


class ListUnmatchedOut(Schema):
    title: str
    reason: Literal["not_found", "several_series", "repeated", "unclear_progress"]


class ListReadOut(Schema):
    column_names: list[str]
    columns: ListColumnsOut  # null for what has to be picked by hand
    matches: list[ListMatchOut]  # only those that would raise progress
    already_count: int
    unmatched_count: int
    unmatched: list[ListUnmatchedOut]  # the first 50


class ImportEntryIn(Schema):
    series_id: Annotated[int, Field(ge=1, le=MAX_ID)]
    unit: Annotated[int, Field(ge=0)]


class ListImportIn(Schema):
    entries: Annotated[list[ImportEntryIn], Field(min_length=1, max_length=MAX_ENTRIES)]
    dry_run: bool


class ListImportOut(Schema):
    updated: int
    unchanged: int
    unlocks: int
