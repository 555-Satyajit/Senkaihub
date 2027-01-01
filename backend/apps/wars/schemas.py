from datetime import datetime
from typing import Literal

from ninja import Schema

from apps.clans.schemas import ClanMiniOut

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
