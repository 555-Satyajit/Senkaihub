import re
import uuid
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

WEEK_KEY_RE = re.compile(r"^(\d{4})-W(\d{2})$")


class PostCategory(models.Model):
    """Admin-configurable post classification (e.g. Fan Art & Illustrations)."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    is_active = models.BooleanField(default=True, db_index=True)
    # Posts in this category may opt into the Apex Art Gallery.
    is_gallery_eligible = models.BooleanField(default=False, db_default=False, db_index=True)
    # AI-assisted and AI-generated posts may compete in The Apex only in these categories.
    is_ai_category = models.BooleanField(default=False, db_default=False)
    # Drawings: posts in this category may enter a clan war.
    is_war_eligible = models.BooleanField(default=False, db_default=False)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "Post Category"
        verbose_name_plural = "Post Categories"
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(slug="all"),
                name="ck_postcategory_slug_not_all",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        super().clean()
        if (self.slug or "").strip().lower() == "all":
            raise ValidationError(
                {"slug": "The slug 'all' is reserved for the overall Apex leaderboard."}
            )


class Post(models.Model):
    """A user-created post in a clan or the public feed."""

    class Audience(models.TextChoices):
        # Who may see it (selectors._visibility_q). Fixed after creation, like the clan.
        PUBLIC = "public"
        CLAN = "clan"  # members of `clan`; only the author once `clan` is null
        SEALED = "sealed"  # a war entry before the results: its author and the clan's leaders

    class ApexStatus(models.TextChoices):
        # Integrity switch for The Apex only; held and excluded posts stay in the feed.
        ELIGIBLE = "eligible"
        HELD = "held"
        EXCLUDED = "excluded"

    class Provenance(models.TextChoices):
        # How the work was made (category says what it is). Fixed after creation in v1.
        ORIGINAL = "original"
        REPOST = "repost"
        AI_ASSISTED = "ai_assisted"
        AI_GENERATED = "ai_generated"

    POLL_DURATION_CHOICES = [
        ("1 day", "1 day"),
        ("3 days", "3 days"),
        ("7 days", "7 days"),
    ]

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
    )
    # Null for the public feed, and once officers take the post out of their clan.
    clan = models.ForeignKey(
        "clans.Clan", null=True, blank=True, on_delete=models.SET_NULL, related_name="posts"
    )
    audience = models.CharField(
        max_length=10,
        choices=Audience.choices,
        default=Audience.PUBLIC,
        db_default=Audience.PUBLIC,
    )
    # A post in a spoiler vault opens for a member whose progress reaches `unlock_unit`.
    vault = models.ForeignKey(
        "clans.ClanVault", null=True, blank=True, on_delete=models.CASCADE, related_name="posts"
    )
    unlock_unit = models.PositiveIntegerField(null=True, blank=True)
    # When officers pinned it in its clan (clans.post_services).
    clan_pinned_at = models.DateTimeField(null=True, blank=True)
    category = models.ForeignKey(
        PostCategory,
        on_delete=models.PROTECT,
        related_name="posts",
    )
    title = models.CharField(max_length=120)
    caption = models.TextField(max_length=2000, blank=True, default="")
    image_url = models.URLField(max_length=500, blank=True, default="")
    thumbnail_url = models.URLField(max_length=500, blank=True, default="")
    blur_data_url = models.TextField(blank=True, default="")
    # The upload the image came from; null for text posts and old ones.
    image_upload = models.OneToOneField(
        "media.MediaUpload", null=True, blank=True, on_delete=models.SET_NULL, related_name="post"
    )
    provenance = models.CharField(
        max_length=16,
        choices=Provenance.choices,
        default=Provenance.ORIGINAL,
        db_default=Provenance.ORIGINAL,
        db_index=True,
    )
    # Link to the original work: required for reposts, optional credit for the rest.
    source_url = models.URLField(max_length=500, blank=True, default="", db_default="")
    # "Verified OC" badge: an admin approved an OriginalProof. Removed for good on exclusion.
    is_verified_oc = models.BooleanField(default=False, db_default=False)
    is_spoiler = models.BooleanField(default=False)
    include_in_gallery = models.BooleanField(default=False, db_default=False)
    spoiler_threshold = models.CharField(max_length=60, blank=True, default="")
    poll_duration = models.CharField(
        max_length=16,
        choices=POLL_DURATION_CHOICES,
        blank=True,
        default="",
    )
    likes_count = models.PositiveIntegerField(default=0)
    # Soul Shards with counts_for_apex=True: trusted users other than the author.
    apex_shards_count = models.PositiveIntegerField(default=0)
    comments_count = models.PositiveIntegerField(default=0)
    views_count = models.PositiveIntegerField(default=0)
    # Admin and integrity only; never exposed in the API. Change it via apps.posts.apex_status.
    apex_status = models.CharField(
        max_length=10,
        choices=ApexStatus.choices,
        default=ApexStatus.ELIGIBLE,
        db_default=ApexStatus.ELIGIBLE,
        db_index=True,
    )
    apex_status_reason = models.CharField(max_length=200, blank=True, default="", db_default="")
    apex_status_changed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["category", "-created_at"],
                name="idx_post_gallery",
                condition=models.Q(include_in_gallery=True),
            ),
            models.Index(fields=["clan", "-created_at"], name="idx_post_clan_feed"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(include_in_gallery=False) | models.Q(audience="public"),
                name="ck_post_gallery_is_public",
            ),
            models.CheckConstraint(
                condition=models.Q(vault__isnull=True, unlock_unit__isnull=True)
                # Without the null check a missing unit would pass: NULL >= 1 isn't false.
                | models.Q(
                    vault__isnull=False,
                    unlock_unit__isnull=False,
                    unlock_unit__gte=1,
                    audience="clan",
                ),
                name="ck_post_vault_is_complete",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.public_id})"


class OriginalProof(models.Model):
    """Private work-in-progress images an artist sent to show that a post is their own work."""

    class Status(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"  # its files are deleted; the author may send another proof

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="proofs")
    uploads = models.ManyToManyField("media.MediaUpload", related_name="proofs")
    note = models.CharField(max_length=300, blank=True, default="")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_proofs",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["post"],
                condition=models.Q(status="pending"),
                name="unique_pending_proof_per_post",
            ),
        ]

    def __str__(self) -> str:
        return f"Proof for post {self.post_id} ({self.status})"


class PollOption(models.Model):
    """An option belonging to a Post's poll (2-4 options per poll)."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="poll_options")
    text = models.CharField(max_length=80)
    votes_count = models.PositiveIntegerField(default=0)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return self.text


class SoulShard(models.Model):
    """A user's Soul Shard (like) on a post."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="shards")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="shards"
    )
    # Decided once, when the shard is recorded (apex_status.shard_counts_for_apex).
    counts_for_apex = models.BooleanField(default=False, db_default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["post", "user"], name="unique_post_shard"),
        ]

    def __str__(self) -> str:
        return f"Shard by user {self.user_id} on post {self.post_id}"


class PollVote(models.Model):
    """A user's vote on a post's poll (one vote per user per post)."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="poll_votes")
    option = models.ForeignKey(PollOption, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="poll_votes"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["post", "user"], name="unique_post_poll_vote"),
        ]

    def __str__(self) -> str:
        return f"Vote by user {self.user_id} for option {self.option_id}"


class PostBookmark(models.Model):
    """A user's saved/bookmarked post."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="bookmarks")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookmarks"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["post", "user"], name="unique_post_bookmark"),
        ]

    def __str__(self) -> str:
        return f"Bookmark by user {self.user_id} on post {self.post_id}"


class PostComment(models.Model):
    """A comment on a post (supports WhatsApp-style quote replies)."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="post_comments"
    )
    reply_to = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="replies",
    )
    content = models.TextField(max_length=1000)
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    reply_count = models.PositiveIntegerField(default=0)
    like_count = models.PositiveIntegerField(default=0)
    idempotency_key = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["post", "created_at", "id"], name="idx_comment_post_cursor"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["author", "idempotency_key"],
                condition=models.Q(idempotency_key__isnull=False),
                name="uq_comment_author_idempotency",
            ),
        ]

    def __str__(self) -> str:
        return f"Comment {self.pk} on post {self.post_id}"


class CommentSoulShard(models.Model):
    """A Soul Shard (like) on a PostComment, unique per user+comment."""

    comment = models.ForeignKey(PostComment, on_delete=models.CASCADE, related_name="soul_shards")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comment_soul_shards"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["comment", "user"], name="uq_comment_soul_shard"),
        ]

    def __str__(self) -> str:
        return f"Shard by user {self.user_id} on comment {self.comment_id}"


class HallOfFameEntry(models.Model):
    """An Apex Hall of Fame placement (top 10 per period and scope).

    Computed entries start provisional and become permanent once published (apex_hof_review).
    Revoked entries stay as a record and keep their post from being placed in that scope again.
    """

    class Status(models.TextChoices):
        PROVISIONAL = "provisional"  # waiting for the review window; admins only
        PUBLISHED = "published"
        REVOKED = "revoked"

    PERIOD_WEEKLY, PERIOD_MONTHLY, PERIOD_YEARLY = "weekly", "monthly", "yearly"
    PERIOD_CHOICES = [
        (PERIOD_WEEKLY, "Weekly"),
        (PERIOD_MONTHLY, "Monthly"),
        (PERIOD_YEARLY, "Yearly"),
    ]

    period_type = models.CharField(max_length=10, choices=PERIOD_CHOICES)
    period_key = models.CharField(max_length=10)  # 2026-W50 | 2026-12 | 2026
    scope = models.CharField(max_length=80, default="all")  # "all" or a PostCategory slug
    rank = models.PositiveSmallIntegerField()  # 1..10
    post = models.ForeignKey(
        Post,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="hall_of_fame_entries",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="hall_of_fame_entries",
    )
    # The clan the author was in when the entry was made. The name and tag are for after it has
    # disbanded.
    clan = models.ForeignKey(
        "clans.Clan", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    clan_name = models.CharField(max_length=40, blank=True, db_default="")
    clan_tag = models.CharField(max_length=5, blank=True, db_default="")
    score = models.FloatField()
    shards = models.PositiveIntegerField(default=0)  # S_period at snapshot time
    comments = models.PositiveIntegerField(default=0)  # C_period at snapshot time
    snapshot = models.JSONField(default=dict)
    is_manual = models.BooleanField(default=False)
    curated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PUBLISHED,
        db_default=Status.PUBLISHED,
    )
    # Null for provisional entries and for ones that predate the review window.
    published_at = models.DateTimeField(null=True, blank=True)
    revoked_reason = models.CharField(max_length=300, blank=True, db_default="")
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["period_type", "-period_key", "scope", "rank"]
        constraints = [
            models.UniqueConstraint(
                fields=["period_type", "period_key", "scope", "rank"],
                condition=~models.Q(status="revoked"),
                name="uq_hof_slot",
            ),
            models.UniqueConstraint(
                fields=["period_type", "period_key", "scope", "post"],
                condition=models.Q(post__isnull=False) & ~models.Q(status="revoked"),
                name="uq_hof_post_per_period",
            ),
            models.CheckConstraint(
                condition=models.Q(rank__gte=1, rank__lte=10),
                name="ck_hof_rank_1_10",
            ),
        ]
        indexes = [
            models.Index(fields=["author", "period_type"], name="idx_hof_author"),
        ]

    def __str__(self) -> str:
        return f"{self.period_type} {self.period_key} [{self.scope}] #{self.rank}"


class ApexSpotlight(models.Model):
    """The Apex Gallery's Category of the Week."""

    week_key = models.CharField(max_length=8, unique=True)  # ISO week, e.g. 2026-W50
    category = models.ForeignKey(
        PostCategory,
        on_delete=models.PROTECT,
        related_name="apex_spotlights",
    )
    headline = models.CharField(max_length=120, blank=True, default="")
    is_auto = models.BooleanField(default=False)  # True when picked by pick_apex_spotlight_task
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-week_key"]

    def __str__(self) -> str:
        return f"{self.week_key}: {self.category}"

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        match = WEEK_KEY_RE.match(self.week_key or "")
        if not match:
            errors["week_key"] = "Week key must match YYYY-WNN (e.g. 2026-W50)."
        else:
            year, week = int(match.group(1)), int(match.group(2))
            try:
                date.fromisocalendar(year, week, 1)
            except ValueError:
                errors["week_key"] = "Week key is not a valid ISO calendar week."
        if self.category_id and not self.category.is_gallery_eligible:
            errors["category"] = "Only gallery-eligible categories can be featured as a spotlight."
        if errors:
            raise ValidationError(errors)
