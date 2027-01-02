from datetime import datetime
from typing import Literal
from uuid import UUID

from ninja import Schema


class DataExportOut(Schema):
    id: UUID
    status: Literal["pending", "ready", "failed"]
    size: int | None  # bytes, once it is ready
    created_at: datetime
    expires_at: datetime | None  # when a ready one is deleted
    next_request_at: datetime | None  # null when another one can be asked for now


class DownloadOut(Schema):
    url: str
