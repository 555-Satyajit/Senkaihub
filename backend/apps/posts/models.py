import uuid

from django.conf import settings
from django.db import models


class PostCategory(models.Model):
    """Admin-configurable post classification (e.g. Fan Art & Illustrations)."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    is_active = models.BooleanField(default=True, db_index=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "Post Category"
        verbose_name_plural = "Post Categories"

    def __str__(self) -> str:
        return self.name


class Post(models.Model):
    """A user-created post in a clan or the public feed."""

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
    clan_name = models.CharField(max_length=80, blank=True, default="")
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
    is_spoiler = models.BooleanField(default=False)
    spoiler_threshold = models.CharField(max_length=60, blank=True, default="")
    poll_duration = models.CharField(
        max_length=16,
        choices=POLL_DURATION_CHOICES,
        blank=True,
        default="",
    )
    likes_count = models.PositiveIntegerField(default=0)
    # Soul Shards from users other than the author (The Apex scoring).
    apex_shards_count = models.PositiveIntegerField(default=0)
    comments_count = models.PositiveIntegerField(default=0)
    views_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.public_id})"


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
