import uuid

from django.conf import settings
from django.db import models


class MediaUpload(models.Model):
    """One file a user uploaded straight to R2, and what processing made of it."""

    class Kind(models.TextChoices):
        BANNER = "banner"
        POST = "post"

    class Status(models.TextChoices):
        PENDING = "pending"  # upload URL issued, file not confirmed yet
        PROCESSING = "processing"  # confirmed, waiting for or inside the Celery task
        READY = "ready"  # converted; result_key holds the WebP
        FAILED = "failed"
        DISCARDED = "discarded"  # replaced or never used; R2 objects deleted

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="uploads"
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    content_type = models.CharField(max_length=50)
    source_key = models.CharField(max_length=300)
    result_key = models.CharField(max_length=300, blank=True)
    # Post images only: the 480px thumbnail and the inline blur placeholder.
    thumb_key = models.CharField(max_length=300, blank=True)
    blur_data_url = models.TextField(blank=True)
    error_code = models.CharField(max_length=50, blank=True)
    # A scanner's own wording for the uploader; empty means "use the message for error_code".
    error_message = models.CharField(max_length=300, blank=True)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    bytes = models.PositiveIntegerField(null=True, blank=True)
    # Post images only: AI generator tags found in the original (scanners.ai_metadata), or null.
    ai_metadata = models.JSONField(null=True, blank=True)
    # Post images only: perceptual hashes of the image and its mirror (scanners.phash), as signed
    # 64-bit numbers; null when the image is too plain to compare.
    phash = models.BigIntegerField(null=True, blank=True)
    phash_mirror = models.BigIntegerField(null=True, blank=True)
    # Post images only: when a post took this upload. It stays set if that post is deleted, so an
    # upload is single-use and its files outlive the post (Hall of Fame snapshots show them).
    claimed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["owner", "created_at"])]

    def __str__(self) -> str:
        return f"{self.kind} {self.id} ({self.status})"
