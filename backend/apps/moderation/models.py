from datetime import datetime

from django.conf import settings
from django.db import models
from django.utils import timezone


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
        STRIKE_LIMIT = "strike_limit"  # about a user, not a post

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


class Report(models.Model):
    """One user's report of a post for one reason. Admins decide on its signal, not on this row."""

    class Reason(models.TextChoices):
        STOLEN_ART = "stolen_art"
        UNDISCLOSED_AI = "undisclosed_ai"
        NSFW = "nsfw"
        POLITICS_RELIGION = "politics_religion"
        HARASSMENT = "harassment"
        SPAM = "spam"
        OTHER = "other"

    # Null once their account is erased.
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="reports_made"
    )
    post = models.ForeignKey("posts.Post", on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField(max_length=20, choices=Reason.choices)
    source_url = models.URLField(max_length=500, blank=True)
    note = models.CharField(max_length=500, blank=True)
    # The evidence this report is part of. It is open until an admin decides on that signal.
    signal = models.ForeignKey(
        IntegritySignal,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reports",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "post", "reason"], name="uq_report_reporter_post_reason"
            ),
        ]
        indexes = [models.Index(fields=["reporter", "created_at"], name="idx_report_quota")]

    def __str__(self) -> str:
        return f"{self.reason} report #{self.pk} on post {self.post_id}"


class ClanReport(models.Model):
    """One user's report of a clan. Admins confirm or dismiss it here, apart from the post queue."""

    class Reason(models.TextChoices):
        OFFENSIVE = "offensive", "Offensive name, image or text"
        IMPERSONATION = "impersonation", "Impersonation"
        POLITICS_RELIGION = "politics_religion", "Politics or religion"
        HARASSMENT = "harassment", "Harassment"
        SPAM = "spam", "Spam"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CONFIRMED = "confirmed", "Confirmed"
        DISMISSED = "dismissed", "Dismissed"

    # Null once their account is erased.
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="clan_reports_made",
    )
    clan = models.ForeignKey("clans.Clan", on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField(max_length=20, choices=Reason)
    note = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.OPEN)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "clan"],
                condition=models.Q(status="open"),
                name="uq_clanreport_one_open",
            ),
        ]
        indexes = [models.Index(fields=["reporter", "created_at"], name="idx_clanreport_quota")]

    def __str__(self) -> str:
        return f"{self.reason} report #{self.pk} on clan {self.clan_id}"


class MemberReport(models.Model):
    """One person's report of somebody, or of one comment of theirs, whose text it keeps whatever
    happens to the comment. Admins confirm or dismiss it here, apart from the post queue."""

    class Reason(models.TextChoices):
        OFFENSIVE = "offensive", "Offensive"
        IMPERSONATION = "impersonation", "Impersonation"
        POLITICS_RELIGION = "politics_religion", "Politics or religion"
        HARASSMENT = "harassment", "Harassment"
        SPAM = "spam", "Spam"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CONFIRMED = "confirmed", "Confirmed"
        DISMISSED = "dismissed", "Dismissed"

    class About(models.TextChoices):
        PERSON = "person", "Person"
        COMMENT = "comment", "Comment"

    # Null once their account is erased.
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="member_reports_made",
    )
    about = models.CharField(max_length=10, choices=About)
    # Who is reported: for a comment, its author.
    person = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="member_reports"
    )
    comment = models.ForeignKey(
        "posts.PostComment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports",
    )
    comment_snapshot = models.TextField(blank=True)
    reason = models.CharField(max_length=20, choices=Reason)
    note = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.OPEN)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "person"],
                condition=models.Q(status="open", about="person"),
                name="uq_memberreport_open_person",
            ),
            models.UniqueConstraint(
                fields=["reporter", "comment"],
                condition=models.Q(status="open", about="comment"),
                name="uq_memberreport_open_comment",
            ),
        ]
        indexes = [models.Index(fields=["reporter", "created_at"], name="idx_memberreport_quota")]

    def __str__(self) -> str:
        return f"{self.reason} report #{self.pk} on {self.about} of {self.person_id}"


class StrikeQuerySet(models.QuerySet):
    def active(self, now: datetime | None = None) -> "StrikeQuerySet":
        return self.filter(revoked_at__isnull=True, expires_at__gt=now or timezone.now())


class Strike(models.Model):
    """A confirmed offence. Written by strike_services, which also bans and lowers trust."""

    class Reason(models.TextChoices):
        STOLEN_ART = "stolen_art"
        UNDISCLOSED_AI = "undisclosed_ai"
        NSFW = "nsfw"
        OTHER = "other"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="strikes"
    )
    reason = models.CharField(max_length=20, choices=Reason.choices)
    signal = models.ForeignKey(
        IntegritySignal, null=True, blank=True, on_delete=models.SET_NULL, related_name="strikes"
    )
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    objects = StrikeQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["signal"], name="uq_strike_signal"),
        ]
        indexes = [models.Index(fields=["user", "expires_at"], name="idx_strike_active")]

    def __str__(self) -> str:
        return f"{self.reason} strike #{self.pk} for user {self.user_id}"


class KeptRecord(models.Model):
    """What stays of an erased account that was struck, banned or locked, so that its owner can't
    come back with a clean record. Written and read by kept_records.

    It names nobody: the hash only tells whether a Google account that signs up is the same one.
    """

    account_hash = models.CharField(max_length=64, unique=True)
    strikes = models.JSONField(default=list)  # reason, created_at and expires_at of each
    apex_banned_until = models.DateTimeField(null=True)
    was_locked = models.BooleanField(default=False)
    # When the last of them is over, and this row goes.
    keep_until = models.DateTimeField(db_index=True)

    def __str__(self) -> str:
        return f"Kept record #{self.pk}"
