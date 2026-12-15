from django.conf import settings
from django.db import models


class IntegritySignal(models.Model):
    """One piece of integrity evidence. Detectors only record these; admins decide."""

    class Kind(models.TextChoices):
        DUPLICATE_IMAGE = "duplicate_image"
        AI_METADATA = "ai_metadata"
        PROVENANCE_CONFLICT = "provenance_conflict"
        NSFW = "nsfw"
        REPORT = "report"
        REVERSE_IMAGE_MATCH = "reverse_image_match"
        SHARD_ANOMALY = "shard_anomaly"

    class Severity(models.TextChoices):
        LOW = "low"
        MEDIUM = "medium"
        HIGH = "high"

    class Status(models.TextChoices):
        OPEN = "open"
        CONFIRMED = "confirmed"
        DISMISSED = "dismissed"

    kind = models.CharField(max_length=30, choices=Kind.choices)
    severity = models.CharField(max_length=10, choices=Severity.choices)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True
    )
    post = models.ForeignKey(
        "posts.Post",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="integrity_signals",
    )
    upload = models.ForeignKey(
        "media.MediaUpload",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="integrity_signals",
    )
    subject_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="integrity_signals",
    )
    details = models.JSONField(default=dict, blank=True)
    # Makes record_signal idempotent per (kind, post) or (kind, upload); empty means no dedupe.
    dedupe_key = models.CharField(max_length=100, blank=True)
    # Reporter or admin who raised it; null means a system detector.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "post", "dedupe_key"],
                condition=models.Q(post__isnull=False) & ~models.Q(dedupe_key=""),
                name="uq_signal_post_dedupe",
            ),
            models.UniqueConstraint(
                fields=["kind", "upload", "dedupe_key"],
                condition=models.Q(upload__isnull=False) & ~models.Q(dedupe_key=""),
                name="uq_signal_upload_dedupe",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "severity", "created_at"], name="idx_signal_queue"),
        ]

    def __str__(self) -> str:
        return f"{self.kind} ({self.severity}, {self.status}) #{self.pk}"
