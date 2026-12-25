import logging

from django.core.cache import cache

from apps.posts.apex_champions import champion_summaries_for_users
from apps.users.models import ArtistLink, Follow, User

logger = logging.getLogger(__name__)

PROFILE_CACHE_TTL = 300  # 5 minutes


def _cache_get(key: str, default=None):
    try:
        return cache.get(key, default)
    except Exception:
        logger.exception("Cache read failed for %s; falling back to Postgres", key)
        return default


def _cache_set(key: str, value, timeout: int | None) -> None:
    try:
        cache.set(key, value, timeout=timeout)
    except Exception:
        logger.exception("Cache write failed for %s", key)


def _compute_shards_earned(user: User) -> int:
    return user.shards_earned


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
    profile = _cache_get(key)
    if profile is None or "apex_champion" not in profile:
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
            "apex_champion": champion_summaries_for_users([user.id]).get(user.id),
            "date_joined": user.date_joined,
        }
        _cache_set(key, profile, timeout=PROFILE_CACHE_TTL)
    return profile


def follow_counts(user_id: int) -> tuple[int, int]:
    """(followers, following) for a user."""
    followers = Follow.objects.filter(following_id=user_id).count()
    following = Follow.objects.filter(follower_id=user_id).count()
    return followers, following


def is_following(follower_id: int, following_id: int) -> bool:
    return Follow.objects.filter(follower_id=follower_id, following_id=following_id).exists()


def artist_links_for_owner(user: User) -> list[ArtistLink]:
    """Every link with its verification code. Only ever show these to `user`."""
    return list(ArtistLink.objects.filter(user=user).order_by("created_at", "pk"))
