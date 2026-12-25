from uuid import UUID

from ninja import File, Router, Schema, Status, UploadedFile
from ninja.security import django_auth

from apps.media import services
from apps.media.models import MediaUpload
from apps.media.schemas import (
    BannerUploadIn,
    BannerUploadStartOut,
    PostUploadIn,
    PostUploadStartOut,
    PostUploadStatusOut,
    UploadStatusOut,
)
from common.auth import onboarded_auth
from common.errors import ErrorOut

router = Router(tags=["media"], auth=onboarded_auth)


def _start_out(upload: MediaUpload, url: str) -> dict:
    return {
        "id": upload.id,
        "upload_url": url,
        "headers": {"Content-Type": upload.content_type},
        "expires_in": services.UPLOAD_URL_TTL,
    }


def _status_out(upload: MediaUpload) -> dict:
    if upload.kind == MediaUpload.Kind.POST:
        urls = {
            **services.post_image_urls(upload),
            "ai_metadata_detected": upload.ai_metadata is not None,
        }
    else:
        urls = {"banner_url": services.banner_url(upload)}
    return {
        "id": upload.id,
        "status": upload.status,
        **urls,
        "error_code": upload.error_code or None,
        "error_message": services.failure_message(upload),
    }


@router.post(
    "/banner-uploads",
    response={201: BannerUploadStartOut, 400: ErrorOut, 401: ErrorOut, 429: ErrorOut},
)
def start_banner_upload(request, payload: BannerUploadIn):
    upload, url = services.start_banner_upload(
        request.auth, content_type=payload.content_type, size=payload.size
    )
    return Status(201, _start_out(upload, url))


@router.post(
    "/banner-uploads/{upload_id}/confirm",
    response={202: UploadStatusOut, 401: ErrorOut, 404: ErrorOut},
)
def confirm_banner_upload(request, upload_id: UUID):
    upload = services.confirm_upload(request.auth, upload_id, MediaUpload.Kind.BANNER)
    return Status(202, _status_out(upload))


class PostImageOut(Schema):
    url: str
    thumbnail_url: str
    blur_data_url: str


@router.post(
    "/post-image",
    response={201: PostImageOut, 400: ErrorOut, 401: ErrorOut, 429: ErrorOut},
)
def upload_post_image(request, file: File[UploadedFile]):
    """Compress a post image to WebP with a 480px thumbnail and LQIP blur, and store in R2."""
    # Read one byte past the limit so oversized files are rejected without loading them whole.
    data = file.read(services.MAX_POST_IMAGE_BYTES + 1)
    return Status(201, services.store_post_image(request.auth, data))


# Read-only, so it keeps plain session auth; every write route needs onboarding.
@router.get(
    "/banner-uploads/{upload_id}",
    response={200: UploadStatusOut, 401: ErrorOut, 404: ErrorOut},
    auth=django_auth,
)
def banner_upload_status(request, upload_id: UUID):
    return _status_out(services.upload_status(request.auth, upload_id, MediaUpload.Kind.BANNER))


@router.post(
    "/post-uploads",
    response={201: PostUploadStartOut, 400: ErrorOut, 401: ErrorOut, 429: ErrorOut},
)
def start_post_upload(request, payload: PostUploadIn):
    """Get a presigned URL to PUT a post's original image straight to R2."""
    upload, url = services.start_post_upload(
        request.auth, content_type=payload.content_type, size=payload.size
    )
    return Status(201, _start_out(upload, url))


@router.post(
    "/post-uploads/{upload_id}/confirm",
    response={202: PostUploadStatusOut, 401: ErrorOut, 404: ErrorOut},
)
def confirm_post_upload(request, upload_id: UUID):
    """Queue processing once the browser's PUT has finished."""
    upload = services.confirm_upload(request.auth, upload_id, MediaUpload.Kind.POST)
    return Status(202, _status_out(upload))


@router.get(
    "/post-uploads/{upload_id}",
    response={200: PostUploadStatusOut, 401: ErrorOut, 404: ErrorOut},
    auth=django_auth,
)
def post_upload_status(request, upload_id: UUID):
    return _status_out(services.upload_status(request.auth, upload_id, MediaUpload.Kind.POST))
