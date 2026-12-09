from django.core.cache import cache
from django.db.models import Sum

from apps.users.models import Follow, User

PROFILE_CACHE_TTL = 300  # 5 minutes


def _compute_shards_earned(user: User) -> int:
    from apps.posts.models import CommentSoulShard, Post

    post_total = Post.objects.filter(author=user).aggregate(total=Sum("likes_count"))["total"] or 0
    comment_total = (
        CommentSoulShard.objects.filter(comment__author=user, comment__is_deleted=False)
        .exclude(user=user)
        .count()
    )
    return max(user.shards_earned, post_total + comment_total)


def username_taken(username: str, *, exclude: User | None = None) -> bool:
    qs = User.objects.filter(username__iexact=username)
    if exclude is not None:
        qs = qs.exclude(pk=exclude.pk)
    return qs.exists()


def user_by_username(username: str) -> User | None:
    return User.objects.filter(username__iexact=username).first()


def profile_cache_key(username: str) -> str:
    return f"profile:{username.lower()}"


def public_profile(username: str) -> dict | None:
    """The cacheable part of a profile (no viewer-specific fields), or None for unknown users."""
    key = profile_cache_key(username)
    profile = cache.get(key)
    if profile is None:
        user = user_by_username(username)
        if user is None:
            return None
        profile = {
            "id": user.id,
            "username": user.username,
            "display_name": user.display_name,
            "bio": user.bio,
            "avatar_url": user.avatar_url,
            "banner_url": user.banner_url,
            "is_private": user.is_private,
            "shards_earned": _compute_shards_earned(user),
            "date_joined": user.date_joined,
        }
        cache.set(key, profile, timeout=PROFILE_CACHE_TTL)
    return profile


def follow_counts(user_id: int) -> tuple[int, int]:
    """(followers, following) for a user."""
    followers = Follow.objects.filter(following_id=user_id).count()
    following = Follow.objects.filter(follower_id=user_id).count()
    return followers, following


def is_following(follower_id: int, following_id: int) -> bool:
    return Follow.objects.filter(follower_id=follower_id, following_id=following_id).exists()
