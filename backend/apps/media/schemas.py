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


class PostUploadIn(BannerUploadIn):
    """Same request as a banner: the file's type and exact size."""


class PostUploadStartOut(BannerUploadStartOut):
    """Same answer as a banner: where and how to PUT the file."""


class PostUploadStatusOut(Schema):
    id: UUID
    status: Literal["pending", "processing", "ready", "failed", "discarded"]
    image_url: str | None = None
    thumbnail_url: str | None = None
    blur_data_url: str | None = None
    # The original carries an AI generator's tags; known once the upload is ready.
    ai_metadata_detected: bool = False
    error_code: str | None = None
    error_message: str | None = None


class ProofUploadIn(BannerUploadIn):
    """Same request as a banner: the file's type and exact size."""


class ProofUploadStartOut(BannerUploadStartOut):
    """Same answer as a banner: where and how to PUT the file."""


class ProofUploadStatusOut(Schema):
    """Proofs are private, so there is no URL here, not even for the uploader."""

    id: UUID
    status: Literal["pending", "processing", "ready", "failed", "discarded"]
    error_code: str | None = None
    error_message: str | None = None


class ClanUploadIn(BannerUploadIn):
    """What the image is for, plus the file's type and exact size."""

    kind: Literal["crest", "banner"]


class ClanUploadStartOut(BannerUploadStartOut):
    """Same answer as a banner: where and how to PUT the file."""


class ClanUploadStatusOut(Schema):
    id: UUID
    status: Literal["pending", "processing", "ready", "failed", "discarded"]
    image_url: str | None = None
    error_code: str | None = None
    error_message: str | None = None


class UploadStatusOut(Schema):
    id: UUID
    status: Literal["pending", "processing", "ready", "failed", "discarded"]
    banner_url: str | None = None
    error_code: str | None = None
    error_message: str | None = None
