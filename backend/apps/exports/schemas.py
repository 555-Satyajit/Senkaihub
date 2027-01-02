from datetime import datetime
from typing import Literal
from uuid import UUID

from ninja import Schema


class ExportFileOut(Schema):
    id: UUID
    size: int  # bytes
    expires_at: datetime  # when it is deleted


class DataExportOut(Schema):
    """How the newest export is doing."""

    status: Literal["pending", "ready", "failed"]
    created_at: datetime
    next_request_at: datetime | None  # null when another one can be asked for now
    file: ExportFileOut | None  # may be of an earlier one, while the newest isn't ready


class DownloadOut(Schema):
    url: str
