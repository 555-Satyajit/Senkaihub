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
