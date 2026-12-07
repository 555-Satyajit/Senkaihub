"""The only module that talks to Cloudflare R2, through its S3-compatible API."""

from functools import cache

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings

# Network and R2 errors worth retrying. Auth and missing-bucket errors also land here; a retry
# is harmless and the task gives up after its retry budget.
STORAGE_ERRORS = (BotoCoreError, ClientError)


class ObjectMissing(Exception):
    pass


class ObjectTooLarge(Exception):
    pass


@cache
def _client():
    return boto3.client(
        "s3",
        endpoint_url=f"https://{settings.R2_ACCOUNT_ID}.r2.cloudflarestorage.com",
        aws_access_key_id=settings.R2_ACCESS_KEY_ID,
        aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
        region_name="auto",
        config=Config(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"}),
    )


def presigned_put_url(key: str, *, content_type: str, content_length: int, expires_in: int) -> str:
    """A URL the browser can PUT exactly one file to. Type and length are part of the signature."""
    return _client().generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.R2_BUCKET_NAME,
            "Key": key,
            "ContentType": content_type,
            "ContentLength": content_length,
        },
        ExpiresIn=expires_in,
    )


def download(key: str, *, max_bytes: int) -> bytes:
    try:
        head = _client().head_object(Bucket=settings.R2_BUCKET_NAME, Key=key)
    except ClientError as exc:
        if exc.response["Error"].get("Code") in ("404", "NoSuchKey", "NotFound"):
            raise ObjectMissing(key) from None
        raise
    if head["ContentLength"] > max_bytes:
        raise ObjectTooLarge(key)
    body = _client().get_object(Bucket=settings.R2_BUCKET_NAME, Key=key)["Body"]
    data = body.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ObjectTooLarge(key)
    return data


def upload(key: str, data: bytes, *, content_type: str, cache_control: str) -> None:
    _client().put_object(
        Bucket=settings.R2_BUCKET_NAME,
        Key=key,
        Body=data,
        ContentType=content_type,
        CacheControl=cache_control,
    )


def delete(key: str) -> None:
    """Deleting a key that does not exist is not an error."""
    _client().delete_object(Bucket=settings.R2_BUCKET_NAME, Key=key)


def public_url(key: str) -> str:
    return f"{settings.R2_PUBLIC_BASE_URL}/{key}"


def key_from_public_url(url: str) -> str | None:
    """The object key behind one of our public URLs, or None for any other URL."""
    prefix = f"{settings.R2_PUBLIC_BASE_URL}/"
    if not settings.R2_PUBLIC_BASE_URL or not url.startswith(prefix):
        return None
    return url.removeprefix(prefix) or None
