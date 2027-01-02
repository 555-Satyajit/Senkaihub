from datetime import datetime, timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    """Custom user so profile fields can be added later without a painful migration."""

    avatar_url = models.CharField(max_length=255, blank=True)
    display_name = models.CharField(max_length=50, blank=True)
    bio = models.CharField(max_length=300, blank=True)
    banner_url = models.CharField(max_length=500, blank=True)
    is_private = models.BooleanField(default=False)
    shards_earned = models.PositiveIntegerField(default=0)
    terms_version = models.CharField(max_length=20, blank=True)
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    # Private: only its owner and admins may see it. Null for accounts that were not asked yet.
    date_of_birth = models.DateField(null=True, blank=True)
    # Null until the user picks a handle, avatar, and accepts the terms after first sign-in.
    onboarded_at = models.DateTimeField(null=True, blank=True)
    # Integrity trust level 0-3 (apps.users.trust), recomputed nightly. Never exposed in the API.
    trust_level = models.PositiveSmallIntegerField(default=0, db_default=0, db_index=True)
    trust_level_updated_at = models.DateTimeField(null=True, blank=True)
    is_verified_artist = models.BooleanField(default=False, db_default=False)
    # Until then the user can't enter The Apex. Set by strikes (moderation.strike_services).
    apex_banned_until = models.DateTimeField(null=True, blank=True)
    # Updated at most once an hour (apps.users.activity). Null until the first visit.
    last_active_at = models.DateTimeField(null=True, blank=True)
    # Outcomes of this user's reports, written by the reports flow.
    reports_upheld = models.PositiveIntegerField(default=0, db_default=0)
    reports_rejected = models.PositiveIntegerField(default=0, db_default=0)

    # Set when its owner deletes the account. It is hidden from then on (apps.users.visibility) and
    # can't be used, but until `erased_from` its owner can sign in and keep it. It has nothing to do
    # with `is_active`, which locks an account and which nobody can undo for themselves.
    deletion_requested_at = models.DateTimeField(null=True, blank=True)
    # Raising it ends every session of this account (session_services.sign_out_everywhere).
    session_version = models.PositiveIntegerField(default=0, db_default=0, editable=False)

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(Lower("username"), name="users_user_username_ci_unique"),
        ]
        indexes = [
            models.Index(
                fields=["deletion_requested_at"],
                condition=models.Q(deletion_requested_at__isnull=False),
                name="users_user_deletion_idx",
            ),
        ]

    def get_session_auth_hash(self):
        return self._with_session_version(super().get_session_auth_hash())

    def get_session_auth_fallback_hash(self):
        for session_hash in super().get_session_auth_fallback_hash():
            yield self._with_session_version(session_hash)

    def _with_session_version(self, session_hash: str) -> str:
        """Each session keeps the hash it began with, and Django refuses it once the two differ."""
        return f"{session_hash}:{self.session_version}" if self.session_version else session_hash

    @property
    def needs_onboarding(self) -> bool:
        """They can't use the account until they have answered something: to finish signing up, or
        whether to keep an account they deleted."""
        return (
            self.onboarded_at is None
            or self.date_of_birth is None
            or self.deletion_requested_at is not None
        )

    @property
    def erased_from(self) -> datetime | None:
        """When a deleted account can't be kept any more. None for every other account."""
        if self.deletion_requested_at is None:
            return None
        return self.deletion_requested_at + timedelta(days=settings.ACCOUNT_DELETION_DAYS)

    @property
    def needs_only_date_of_birth(self) -> bool:
        """Finished signing up before we asked for the date."""
        return self.onboarded_at is not None and self.date_of_birth is None


class Follow(models.Model):
    follower = models.ForeignKey(User, on_delete=models.CASCADE, related_name="following_relations")
    following = models.ForeignKey(User, on_delete=models.CASCADE, related_name="follower_relations")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["follower", "following"], name="users_follow_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.follower_id} -> {self.following_id}"


class FollowRequest(models.Model):
    """Somebody waiting to follow a private account. Accepting turns it into a Follow."""

    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="follow_requests_sent")
    target = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="follow_requests_received"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["sender", "target"], name="users_followrequest_unique"),
        ]
        indexes = [
            models.Index(fields=["target", "-created_at"], name="users_followrequest_inbox_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.sender_id} asks {self.target_id}"


class Block(models.Model):
    """Somebody who doesn't want to see another person or be reached by them.

    It hides each from the other (apps.users.visibility). Only the blocker ever learns of it.
    """

    blocker = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocks_made")
    blocked = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocks_received")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["blocker", "blocked"], name="users_block_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.blocker_id} blocked {self.blocked_id}"


class ArtistLink(models.Model):
    """An art profile elsewhere that a user claims, checked by an admin through a code in its bio.

    `handle` and `profile_url` come from apps.users.artist_links, never straight from the user.
    """

    class Platform(models.TextChoices):
        PIXIV = "pixiv", "Pixiv"
        X = "x", "X"
        BLUESKY = "bluesky", "Bluesky"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="artist_links")
    platform = models.CharField(max_length=10, choices=Platform)
    profile_url = models.CharField(max_length=300)
    handle = models.CharField(max_length=255)
    verification_code = models.CharField(max_length=20)
    status = models.CharField(
        max_length=10, choices=Status, default=Status.PENDING, db_default=Status.PENDING
    )
    verified_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Handles are stored normalized, so this also catches different spellings of one.
            models.UniqueConstraint(
                fields=["platform", "handle"],
                condition=models.Q(status="verified"),
                name="users_artistlink_verified_handle_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "created_at"], name="users_artistlink_queue_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.platform}:{self.handle} ({self.status})"
