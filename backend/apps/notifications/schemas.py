from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from ninja import Schema
from pydantic import Field, model_validator

NotificationKind = Literal[
    "follow",
    "follow_request",
    "comment",
    "reply",
    "clan_application",
    "clan_accepted",
    "clan_rejected",
    "clan_invited",
    "clan_role_changed",
    "clan_kicked",
    "clan_leader_changed",
    "clan_disbanded",
    "war_matched",
    "war_cancelled",
    "war_result",
    "report_decided",
    "content_removed",
    "export_ready",
]


NotificationGroup = Literal["comments", "followers", "clan_requests", "clan_changes", "clan_wars"]
NotificationChoiceValue = Literal["popup", "bell", "off"]


class NotificationActorOut(Schema):
    username: str
    display_name: str
    avatar_url: str


class NotificationClanOut(Schema):
    slug: str | None  # null when the clan has no page any more
    name: str
    tag: str
    crest_url: str


class NotificationPostOut(Schema):
    public_id: UUID
    title: str


class NotificationOut(Schema):
    id: int
    kind: NotificationKind
    actor: NotificationActorOut | None
    clan: NotificationClanOut | None
    post: NotificationPostOut | None
    role: str | None  # clan_role_changed: the new role
    invite_code: str | None  # clan_invited
    is_new_leader: bool  # clan_leader_changed: the reader is the new leader
    has_bye: bool  # war_matched: the clan has no opponent this time
    war_outcome: Literal["win", "loss", "draw", "bye"] | None  # war_result
    about: Literal["person", "comment", "message"] | None  # report_decided, content_removed
    is_upheld: bool | None  # report_decided: the report was right
    reason: str | None  # content_removed: why, or "" for the guidelines in general
    is_read: bool
    created_at: datetime


class NotificationPageOut(Schema):
    items: list[NotificationOut]
    next_cursor: str | None


class UnreadCountOut(Schema):
    count: int


class NotificationReadIn(Schema):
    """Either `ids` or `all: true`."""

    ids: Annotated[list[int], Field(max_length=100)] | None = None
    all: bool = False

    @model_validator(mode="after")
    def one_of_them(self):
        if self.all == (self.ids is not None):
            raise ValueError("Send either ids or all.")
        return self


class NotificationGroupOut(Schema):
    group: NotificationGroup
    choice: NotificationChoiceValue
    choices: list[NotificationChoiceValue]  # those this group allows


class PauseOut(Schema):
    is_paused: bool
    until: datetime | None  # null while paused: until it is turned back on


class QuietHoursOut(Schema):
    is_on: bool
    start: str  # "HH:MM", in the time zone below
    end: str
    time_zone: str


class NotificationSettingsOut(Schema):
    groups: list[NotificationGroupOut]
    pause: PauseOut
    quiet_hours: QuietHoursOut
    hide_details: bool


ClockTime = Annotated[str, Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]


class QuietHoursIn(Schema):
    is_on: bool
    start: ClockTime
    end: ClockTime
    time_zone: Annotated[str, Field(max_length=64)]  # an IANA name, such as Europe/Paris


class NotificationSettingsIn(Schema):
    """Only what is sent changes."""

    groups: dict[NotificationGroup, NotificationChoiceValue] | None = None
    pause: Literal["1h", "8h", "until_on", "off"] | None = None  # starts now
    quiet_hours: QuietHoursIn | None = None
    hide_details: bool | None = None


class PushConfigOut(Schema):
    is_available: bool
    public_key: str  # empty while push isn't available


class PushDeviceIn(Schema):
    """What the browser's PushSubscription holds."""

    endpoint: Annotated[str, Field(max_length=2000)]
    p256dh: Annotated[str, Field(max_length=100)]
    auth: Annotated[str, Field(max_length=50)]


class PushDeviceRemoveIn(Schema):
    endpoint: Annotated[str, Field(max_length=2000)]
