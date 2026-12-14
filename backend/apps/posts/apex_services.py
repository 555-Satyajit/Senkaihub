from datetime import datetime, timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from .models import Post
from .selectors import _serialize_author


def eligible_author_q(now: datetime | None = None, prefix: str = "author__") -> Q:
    """Q for authors who pass every Apex gate. prefix="" filters User directly."""
    now = now or timezone.now()
    cutoff = now - timedelta(days=settings.APEX_MIN_ACCOUNT_AGE_DAYS)
    return Q(
        **{
            f"{prefix}date_joined__lte": cutoff,
            f"{prefix}shards_earned__gte": settings.APEX_MIN_SHARDS_EARNED,
            f"{prefix}is_private": False,
            f"{prefix}is_active": True,
        }
    )


def is_author_apex_eligible(user, now: datetime | None = None) -> bool:
    """Check all Apex author gates in Python on an already-loaded user (no DB query)."""
    now = now or timezone.now()
    cutoff = now - timedelta(days=settings.APEX_MIN_ACCOUNT_AGE_DAYS)
    return (
        not user.is_private
        and user.is_active
        and user.date_joined <= cutoff
        and user.shards_earned >= settings.APEX_MIN_SHARDS_EARNED
    )


def build_hof_snapshot(post: Post) -> dict:
    """Build the immutable Hall of Fame snapshot dict for a post."""
    author = _serialize_author(post.author)
    category = post.category
    return {
        "post_public_id": str(post.public_id),
        "title": post.title,
        "thumbnail_url": post.thumbnail_url,
        "image_url": post.image_url,
        "blur_data_url": post.blur_data_url,
        "category_slug": category.slug,
        "category_name": category.name,
        "author_username": author["username"],
        "author_display_name": author["display_name"],
        "author_avatar_url": author["avatar_url"],
    }
