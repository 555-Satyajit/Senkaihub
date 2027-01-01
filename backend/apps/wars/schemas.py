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


class WarResultPostOut(Schema):
    public_id: UUID
    title: str
    image_url: str
    thumbnail_url: str
    blur_data_url: str
    is_spoiler: bool


class WarResultEntryOut(Schema):
    votes: int  # without the ones an admin voided
    artist: ClanPersonOut | None  # null for a private creator or a deleted account
    private_creator: bool
    post: WarResultPostOut | None  # null for a private creator and when it was removed


class WarDuelOut(Schema):
    slot: int
    entry_a: WarResultEntryOut | None  # null when the clan had no drawing here
    entry_b: WarResultEntryOut | None
    result: Literal["a", "b", "draw"]
    is_walkover: bool  # a drawing was missing or didn't count, so the votes didn't decide


class WarResultMatchOut(WarMatchOut):
    result: MatchResult
    duels: list[WarDuelOut]


class WarResultsOut(Schema):
    war_id: int
    season: int
    number: int
    theme: WarThemeOut
    results_at: datetime
    matches: list[WarResultMatchOut]


class WarSeasonOut(Schema):
    number: int
    status: Literal["active", "finished"]
    starts_at: datetime
    ends_at: datetime


class WarStandingOut(Schema):
    rank: int
    clan: ClanMiniOut | None  # null for a clan that is suspended or disbanded by now
    vp: int
    wins: int
    draws: int
    losses: int
    byes: int
    duels_won: int


class WarLeaderboardOut(Schema):
    season: WarSeasonOut | None  # null before the first season
    seasons: list[int]  # every season's number, newest first
    items: list[WarStandingOut]  # the first 100
    mine: WarStandingOut | None  # the caller's clan, wherever it stands


class WarRecordOut(Schema):
    wins: int
    draws: int
    losses: int
    byes: int


class ClanSeasonRecordOut(WarRecordOut):
    number: int
    is_finished: bool
    vp: int
    rank: int


class ClanWarOut(Schema):
    war_id: int
    season: int
    number: int
    theme: str
    results_at: datetime
    opponent: ClanMiniOut | None  # null for a bye, and for a clan that is hidden or gone by now
    outcome: Literal["win", "loss", "draw", "bye"]
    duels_won: int
    duels_lost: int
    vp: int


class ClanWarPageOut(Schema):
    record: WarRecordOut  # over all seasons
    season: ClanSeasonRecordOut | None  # the last season it has a result in
    items: list[ClanWarOut]
    next_cursor: str | None


class VoteIn(Schema):
    choice: Literal["left", "right"]
