from typing import Literal
from uuid import UUID

from ninja import Field, Schema


class BannerUploadIn(Schema):
    content_type: str = Field(max_length=50)
    size: int = Field(gt=0)


class BannerUploadStartOut(Schema):
    id: UUID
    upload_url: str
    # Headers the PUT must send exactly as given; they are part of the signature.
    headers: dict[str, str]
    expires_in: int


class UploadStatusOut(Schema):
    id: UUID
    status: Literal["pending", "processing", "ready", "failed", "discarded"]
    banner_url: str | None = None
    error_code: str | None = None
    error_message: str | None = None
