from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from ninja import Field, Schema

from apps.clans.schemas import ClanMiniOut, ClanPersonOut

WarStatus = Literal["registration", "submission", "voting", "review", "published", "cancelled"]
MatchResult = Literal["a", "b", "draw", "bye"]


class WarThemeOut(Schema):
    title: str
    description: str


class WarMatchOut(Schema):
    id: int
    # Null for a clan that is suspended or disbanded by now, and for the missing side of a bye.
    clan_a: ClanMiniOut | None
    clan_b: ClanMiniOut | None
    is_bye: bool
    result: MatchResult | None  # null until the war is published


class WarViewerOut(Schema):
    """What the caller's clan is in this war. The only source for which controls to show."""

    clan_slug: str
    registered: bool
    match_id: int | None
    has_bye: bool
    can_manage: bool  # may register the clan and choose its lineup
    can_register: bool
    can_withdraw: bool
    can_submit: bool
    can_set_lineup: bool


class WarOut(Schema):
    id: int
    season: int
    number: int
    theme: WarThemeOut
    status: WarStatus
    starts_at: datetime
    registration_closes_at: datetime
    submissions_close_at: datetime
    voting_closes_at: datetime
    results_at: datetime
    # Compare the times above with this, not with the visitor's clock.
    server_time: datetime
    matches: list[WarMatchOut]
    viewer: WarViewerOut | None  # null without a clan


class WarScheduleOut(Schema):
    server_time: datetime
    next_opens_at: datetime  # in the past for the few minutes until the next war is there
    last_results_war_id: int | None


class WarEntryIn(Schema):
    # Posts have their own limits; these only bound the request.
    title: Annotated[str, Field(max_length=500)]
    caption: Annotated[str, Field(max_length=5000)] = ""
    category_slug: Annotated[str, Field(max_length=100)]
    image_upload_id: UUID


class WarEntryOut(Schema):
    id: int
    artist: ClanPersonOut
    is_mine: bool
    post_id: UUID
    title: str
    caption: str
    image_url: str
    thumbnail_url: str
    blur_data_url: str
    slot: int | None  # its place in the lineup; only those who choose the lineup are told
    created_at: datetime


class WarLineupIn(Schema):
    entry_ids: Annotated[list[int], Field(max_length=50)]


class BallotImageOut(Schema):
    image_url: str


class BallotDuelOut(Schema):
    """Two drawings. Never add anything that could tell whose they are or who is winning."""

    id: UUID
    theme: str
    left: BallotImageOut
    right: BallotImageOut


class BallotOut(Schema):
    duel: BallotDuelOut | None
    remaining: int  # with the skipped ones


class VoteIn(Schema):
    choice: Literal["left", "right"]
