from typing import Literal
from uuid import UUID

from ninja import Schema

from .models import Report


class ReportIn(Schema):
    post_id: UUID
    reason: Report.Reason
    source_url: str = ""
    note: str = ""


class ReportOut(Schema):
    id: int


ClanReportReason = Literal[
    "offensive", "impersonation", "politics_religion", "harassment", "spam", "other"
]


class ClanReportIn(Schema):
    clan_slug: str
    reason: ClanReportReason
    note: str = ""


class PersonReportIn(Schema):
    username: str
    reason: ClanReportReason
    note: str = ""


class CommentReportIn(Schema):
    comment_id: int
    reason: Literal["harassment", "offensive", "politics_religion", "spam", "other"]
    note: str = ""
