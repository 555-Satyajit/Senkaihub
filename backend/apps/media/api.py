from uuid import UUID

from ninja import Router, Status
from ninja.security import django_auth

from apps.media import services
from apps.media.models import CLAN_KINDS, MediaUpload
from apps.media.schemas import (
    BannerUploadIn,
    BannerUploadStartOut,
    ClanUploadIn,
    ClanUploadStartOut,
    ClanUploadStatusOut,
    PostUploadIn,
    PostUploadStartOut,
    PostUploadStatusOut,
    ProofUploadIn,
    ProofUploadStartOut,
    ProofUploadStatusOut,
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


def _kind_fields(upload: MediaUpload) -> dict:
    match upload.kind:
        case MediaUpload.Kind.POST:
            return {
                **services.post_image_urls(upload),
                "ai_metadata_detected": upload.ai_metadata is not None,
            }
        case MediaUpload.Kind.BANNER:
            return {"banner_url": services.result_url(upload)}
        case MediaUpload.Kind.CLAN_CREST | MediaUpload.Kind.CLAN_BANNER:
            return {"image_url": services.result_url(upload)}
        case _:  # proofs are private: never a URL
            return {}


def _status_out(upload: MediaUpload) -> dict:
    return {
        "id": upload.id,
        "status": upload.status,
        **_kind_fields(upload),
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


@router.post(
    "/proof-uploads",
    response={201: ProofUploadStartOut, 400: ErrorOut, 401: ErrorOut, 429: ErrorOut, 503: ErrorOut},
)
def start_proof_upload(request, payload: ProofUploadIn):
    """Get a presigned URL to PUT a work-in-progress image into the private bucket."""
    upload, url = services.start_proof_upload(
        request.auth, content_type=payload.content_type, size=payload.size
    )
    return Status(201, _start_out(upload, url))


@router.post(
    "/proof-uploads/{upload_id}/confirm",
    response={202: ProofUploadStatusOut, 401: ErrorOut, 404: ErrorOut},
)
def confirm_proof_upload(request, upload_id: UUID):
    """Queue processing once the browser's PUT has finished."""
    upload = services.confirm_upload(request.auth, upload_id, MediaUpload.Kind.PROOF)
    return Status(202, _status_out(upload))


@router.get(
    "/proof-uploads/{upload_id}",
    response={200: ProofUploadStatusOut, 401: ErrorOut, 404: ErrorOut},
    auth=django_auth,
)
def proof_upload_status(request, upload_id: UUID):
    return _status_out(services.upload_status(request.auth, upload_id, MediaUpload.Kind.PROOF))


@router.post(
    "/clan-uploads",
    response={201: ClanUploadStartOut, 400: ErrorOut, 401: ErrorOut, 429: ErrorOut},
)
def start_clan_upload(request, payload: ClanUploadIn):
    """Get a presigned URL to PUT a clan's crest or banner straight to R2."""
    kinds = {"crest": MediaUpload.Kind.CLAN_CREST, "banner": MediaUpload.Kind.CLAN_BANNER}
    upload, url = services.start_clan_upload(
        request.auth,
        kind=kinds[payload.kind],
        content_type=payload.content_type,
        size=payload.size,
    )
    return Status(201, _start_out(upload, url))


@router.post(
    "/clan-uploads/{upload_id}/confirm",
    response={202: ClanUploadStatusOut, 401: ErrorOut, 404: ErrorOut},
)
def confirm_clan_upload(request, upload_id: UUID):
    """Queue processing once the browser's PUT has finished."""
    upload = services.confirm_upload(request.auth, upload_id, *CLAN_KINDS)
    return Status(202, _status_out(upload))


@router.get(
    "/clan-uploads/{upload_id}",
    response={200: ClanUploadStatusOut, 401: ErrorOut, 404: ErrorOut},
    auth=django_auth,
)
def clan_upload_status(request, upload_id: UUID):
    return _status_out(services.upload_status(request.auth, upload_id, *CLAN_KINDS))
