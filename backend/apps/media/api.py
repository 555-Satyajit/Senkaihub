import base64
import io
import uuid
from uuid import UUID

from ninja import File, Router, Schema, Status, UploadedFile
from ninja.errors import HttpError
from ninja.security import django_auth
from PIL import Image, ImageOps

from apps.media import services, storage
from apps.media.models import MediaUpload
from apps.media.schemas import BannerUploadIn, BannerUploadStartOut, UploadStatusOut
from common.errors import ErrorOut

router = Router(tags=["media"], auth=django_auth)


def _status_out(upload: MediaUpload) -> dict:
    failed = upload.status == MediaUpload.Status.FAILED
    return {
        "id": upload.id,
        "status": upload.status,
        "banner_url": services.banner_url(upload),
        "error_code": upload.error_code or None,
        "error_message": services.error_message(upload.error_code) if failed else None,
    }


@router.post(
    "/banner-uploads",
    response={201: BannerUploadStartOut, 400: ErrorOut, 401: ErrorOut, 429: ErrorOut},
)
def start_banner_upload(request, payload: BannerUploadIn):
    upload, url = services.start_banner_upload(
        request.auth, content_type=payload.content_type, size=payload.size
    )
    return Status(
        201,
        {
            "id": upload.id,
            "upload_url": url,
            "headers": {"Content-Type": upload.content_type},
            "expires_in": services.UPLOAD_URL_TTL,
        },
    )


@router.post(
    "/banner-uploads/{upload_id}/confirm",
    response={202: UploadStatusOut, 401: ErrorOut, 404: ErrorOut},
)
def confirm_banner_upload(request, upload_id: UUID):
    return Status(202, _status_out(services.confirm_upload(request.auth, upload_id)))


class PostImageOut(Schema):
    url: str
    thumbnail_url: str
    blur_data_url: str


MAX_POST_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


def _encode_webp(img: Image.Image, max_width: int, quality: int = 85) -> bytes:
    copy = img.copy()
    if copy.width > max_width:
        ratio = max_width / copy.width
        copy = copy.resize((max_width, max(1, int(copy.height * ratio))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    copy.save(buf, format="WEBP", quality=quality, method=4)
    return buf.getvalue()


@router.post(
    "/post-image",
    response={201: PostImageOut, 400: ErrorOut, 401: ErrorOut},
)
def upload_post_image(request, file: File[UploadedFile]):
    """Compress a post image to WebP with a 480px thumbnail and LQIP blur, and store in R2."""
    raw = file.read()
    if not raw or len(raw) > MAX_POST_IMAGE_BYTES:
        raise HttpError(400, "Image must be non-empty and under 10 MB.")

    try:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        full_bytes = _encode_webp(img, 1600, quality=85)
        thumb_bytes = _encode_webp(img, 480, quality=80)

        lqip = img.copy()
        lqip.thumbnail((16, 16), Image.Resampling.LANCZOS)
        lqip_buf = io.BytesIO()
        lqip.save(lqip_buf, format="WEBP", quality=60)
        blur_data_url = (
            f"data:image/webp;base64,{base64.b64encode(lqip_buf.getvalue()).decode('ascii')}"
        )
    except Exception as exc:
        raise HttpError(400, "Invalid or unsupported image file.") from exc

    file_id = uuid.uuid4().hex
    full_key = f"posts/{request.auth.id}/{file_id}.webp"
    thumb_key = f"posts/{request.auth.id}/{file_id}_thumb.webp"
    cache_ctrl = "public, max-age=31536000, immutable"
    storage.upload(full_key, full_bytes, content_type="image/webp", cache_control=cache_ctrl)
    storage.upload(thumb_key, thumb_bytes, content_type="image/webp", cache_control=cache_ctrl)
    return Status(
        201,
        {
            "url": storage.public_url(full_key),
            "thumbnail_url": storage.public_url(thumb_key),
            "blur_data_url": blur_data_url,
        },
    )


@router.get(
    "/banner-uploads/{upload_id}", response={200: UploadStatusOut, 401: ErrorOut, 404: ErrorOut}
)
def banner_upload_status(request, upload_id: UUID):
    return _status_out(services.upload_status(request.auth, upload_id))
