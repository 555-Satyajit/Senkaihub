from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from ninja import Field, Schema

from apps.clans.schemas import ClanPersonOut, LongText, Role, ShortText


class ChatQuoteOut(Schema):
    """The message being answered, shortened."""

    id: int
    author: ClanPersonOut
    body: str | None  # null once deleted
    deleted: bool


class ChatMessageOut(Schema):
    """Also the data of a `chat.message` event."""

    id: int
    room_id: int
    client_id: UUID
    author: ClanPersonOut
    body: str | None  # null once deleted
    reply_to: ChatQuoteOut | None
    created_at: datetime
    deleted: bool


class ChatMessagePageOut(Schema):
    items: list[ChatMessageOut]  # oldest first
    has_more: bool  # in the direction that was asked for


class ChatRoomOut(Schema):
    id: int
    name: str
    description: str
    min_role: Role
    is_main: bool
    unread_count: Annotated[int, Field(le=99)]
    last_message: ChatMessageOut | None


class ChatRoomsOut(Schema):
    rooms: list[ChatRoomOut]
    muted_until: datetime | None  # the caller's own mute


class ChatRoomIn(Schema):
    name: ShortText
    description: ShortText = ""
    min_role: Role = "member"


class ChatRoomUpdateIn(Schema):
    # Optional but not nullable, as in ClanUpdateIn.
    name: ShortText = None
    description: ShortText = None
    min_role: Role = None


class ChatMessageIn(Schema):
    body: LongText
    client_id: UUID
    reply_to: int | None = None


class ChatReadIn(Schema):
    message_id: int


class ChatReportIn(Schema):
    reason: Literal["harassment", "offensive", "politics_religion", "spam", "other"]


class ChatMuteIn(Schema):
    hours: Literal[1, 24, 168]


class ChatMuteOut(Schema):
    username: str
    muted_until: datetime
