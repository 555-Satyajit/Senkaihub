"""Finds posts of other people that show the same image, and tells the admins about both."""

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.media import selectors
from apps.media.models import MediaUpload
from apps.moderation.models import IntegritySignal
from apps.moderation.services import record_signal
from apps.posts.models import Post

# A popular image can have many copies; the closest ones are evidence enough.
MAX_MATCHES = 5
# A new post's own task needs a moment; after this it counts as lost.
CHECK_OVERDUE_AFTER = timedelta(minutes=10)
MISSED_CHECKS_PER_RUN = 500

logger = logging.getLogger(__name__)


def _flag(post: Post, other: Post, distance: int) -> None:
    """Record on `post` that `other` shows the same image. One signal per pair and side."""
    with transaction.atomic():
        # The post first, then its signals: the same lock order as decide_post.
        if not Post.objects.select_for_update().filter(pk=post.pk).exists():
            return
        record_signal(
            kind=IntegritySignal.Kind.DUPLICATE_IMAGE,
            severity=IntegritySignal.Severity.HIGH,
            post=post,
            upload=post.image_upload,
            subject_user=post.author,
            details={
                "same_image_as": str(other.public_id),
                "by": other.author.username,
                "posted": "after it" if post.created_at > other.created_at else "before it",
                "distance": distance,
            },
            dedupe_key=f"dup:{other.image_upload_id}",
        )


def check_duplicate_image(post_id: int) -> int:
    """Flag a new post and every similar post of someone else. Returns the number of matches.

    Runs after the post is saved, so of two copies posted at once at least one sees the other.
    Safe to run again: a signal an admin already decided stays decided.
    """
    posts = Post.objects.select_related("author", "image_upload")
    post = posts.filter(pk=post_id).first()
    if post is None or post.image_upload is None or post.image_upload.phash is None:
        return 0
    matches = selectors.find_similar_post_uploads(
        post.image_upload.phash,
        post.image_upload.phash_mirror,
        exclude_owner_id=post.author_id,
        max_distance=settings.INTEGRITY_PHASH_MAX_DISTANCE,
    )[:MAX_MATCHES]
    others = posts.in_bulk([other_id for _, other_id, _ in matches])
    for _, other_id, distance in matches:
        if other := others.get(other_id):
            _flag(post, other, distance)
            _flag(other, post, distance)
    # Last, so a check that breaks off is made up for by check_missed_duplicates.
    MediaUpload.objects.filter(pk=post.image_upload_id).update(duplicates_checked_at=timezone.now())
    return len(matches)


def check_missed_duplicates() -> None:
    """Check posts whose own check never finished, oldest first."""
    missed = Post.objects.filter(
        image_upload__phash__isnull=False,
        image_upload__duplicates_checked_at__isnull=True,
        created_at__lt=timezone.now() - CHECK_OVERDUE_AFTER,
    ).order_by("pk")
    for post_id in list(missed.values_list("pk", flat=True)[:MISSED_CHECKS_PER_RUN]):
        try:
            check_duplicate_image(post_id)
        except Exception:
            logger.exception("Could not check post %s for copies", post_id)
