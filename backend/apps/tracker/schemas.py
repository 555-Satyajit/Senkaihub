from datetime import datetime
from typing import Annotated, Literal

from ninja import Field, Schema

SeriesKindName = Literal["anime", "manga"]


class SeriesOut(Schema):
    id: int
    title: str
    title_native: str
    kind: SeriesKindName
    total_units: int | None  # null when unknown or still running
    total_confirmed: bool  # only a confirmed total limits progress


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
