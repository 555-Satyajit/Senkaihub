import uuid

from django.conf import settings
from django.db import models


class MediaUpload(models.Model):
    """One file a user uploaded straight to R2, and what processing made of it."""

    class Kind(models.TextChoices):
        BANNER = "banner"
        POST = "post"
        CLAN_CREST = "clan_crest"
        CLAN_BANNER = "clan_banner"
        PROOF = "proof"  # private: its files live in R2_PRIVATE_BUCKET and have no public URL

    class Status(models.TextChoices):
        PENDING = "pending"  # upload URL issued, file not confirmed yet
        PROCESSING = "processing"  # confirmed, waiting for or inside the Celery task
        READY = "ready"  # converted; result_key holds the WebP
        FAILED = "failed"
        DISCARDED = "discarded"  # replaced or never used; R2 objects deleted

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Null for an image that a clan kept when its uploader's account was erased.
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, related_name="uploads"
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    content_type = models.CharField(max_length=50)
    # The original, until its file is deleted. It still has its metadata, which can include GPS.
    source_key = models.CharField(max_length=300, blank=True)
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
    # Post images and proofs: AI generator tags found in the original (scanners.ai_metadata).
    ai_metadata = models.JSONField(null=True, blank=True)
    # Post images only: perceptual hashes of the image and its mirror (scanners.phash), as signed
    # 64-bit numbers; null when the image is too plain to compare.
    phash = models.BigIntegerField(null=True, blank=True)
    phash_mirror = models.BigIntegerField(null=True, blank=True)
    # When the post using this image was compared with everyone else's (media.duplicates).
    duplicates_checked_at = models.DateTimeField(null=True, blank=True)
    # When a post, a clan or a proof took this upload, which makes it single-use. It stays set if
    # the post is deleted, so a post image outlives its post (Hall of Fame snapshots show it).
    claimed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["owner", "created_at"])]

    def __str__(self) -> str:
        return f"{self.kind} {self.id} ({self.status})"

    @property
    def is_private(self) -> bool:
        return self.kind == self.Kind.PROOF


# The uploads a clan can use: a square crest and a wide banner.
CLAN_KINDS = (MediaUpload.Kind.CLAN_CREST, MediaUpload.Kind.CLAN_BANNER)
