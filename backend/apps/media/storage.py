"""The only module that talks to Cloudflare R2, through its S3-compatible API."""

from functools import cache
from typing import BinaryIO

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings


class PrivateBucketMissing(Exception):
    """R2_PRIVATE_BUCKET is unset or is the public bucket, so private files have no safe place."""


# Network and R2 errors worth retrying. Auth and missing-bucket errors also land here; a retry
# is harmless and the task gives up after its retry budget.
STORAGE_ERRORS = (BotoCoreError, ClientError, PrivateBucketMissing)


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


def private_bucket() -> str:
    """The bucket for files that must never be public. Raises instead of using the public one."""
    bucket = settings.R2_PRIVATE_BUCKET
    if not bucket or bucket == settings.R2_BUCKET_NAME:
        raise PrivateBucketMissing
    return bucket


def _bucket(private: bool) -> str:
    return private_bucket() if private else settings.R2_BUCKET_NAME


def presigned_put_url(
    key: str, *, content_type: str, content_length: int, expires_in: int, private: bool = False
) -> str:
    """A URL the browser can PUT exactly one file to. Type and length are part of the signature."""
    return _client().generate_presigned_url(
        "put_object",
        Params={
            "Bucket": _bucket(private),
            "Key": key,
            "ContentType": content_type,
            "ContentLength": content_length,
        },
        ExpiresIn=expires_in,
    )


def presigned_private_url(key: str, *, expires_in: int, filename: str = "") -> str:
    """A link that shows one private file until it expires, or saves it under `filename`."""
    params = {"Bucket": private_bucket(), "Key": key}
    if filename:
        params["ResponseContentDisposition"] = f'attachment; filename="{filename}"'
    return _client().generate_presigned_url("get_object", Params=params, ExpiresIn=expires_in)


def download(key: str, *, max_bytes: int, private: bool = False) -> bytes:
    bucket = _bucket(private)
    try:
        head = _client().head_object(Bucket=bucket, Key=key)
    except ClientError as exc:
        if exc.response["Error"].get("Code") in ("404", "NoSuchKey", "NotFound"):
            raise ObjectMissing(key) from None
        raise
    if head["ContentLength"] > max_bytes:
        raise ObjectTooLarge(key)
    body = _client().get_object(Bucket=bucket, Key=key)["Body"]
    data = body.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ObjectTooLarge(key)
    return data


def upload(
    key: str,
    data: bytes | BinaryIO,
    *,
    content_type: str,
    cache_control: str,
    private: bool = False,
) -> None:
    _client().put_object(
        Bucket=_bucket(private),
        Key=key,
        Body=data,
        ContentType=content_type,
        CacheControl=cache_control,
    )


def delete(key: str, *, private: bool = False) -> None:
    """Deleting a key that does not exist is not an error."""
    _client().delete_object(Bucket=_bucket(private), Key=key)


def public_url(key: str) -> str:
    return f"{settings.R2_PUBLIC_BASE_URL}/{key}"


def key_from_public_url(url: str) -> str | None:
    """The object key behind one of our public URLs, or None for any other URL."""
    prefix = f"{settings.R2_PUBLIC_BASE_URL}/"
    if not settings.R2_PUBLIC_BASE_URL or not url.startswith(prefix):
        return None
    return url.removeprefix(prefix) or None
