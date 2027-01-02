import logging

from django.core.cache import cache

from apps.posts.apex_champions import champion_summaries_for_users
from apps.users.models import ArtistLink, Block, Follow, User

logger = logging.getLogger(__name__)

PROFILE_CACHE_TTL = 300  # 5 minutes
# Keys added to the cached profile over time. An entry missing one was cached by older code.
PROFILE_CACHE_ADDED_KEYS = ("apex_champion", "is_verified_artist", "artist_links")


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
    if "\x00" in username:  # Postgres refuses NUL characters
        return None
    return User.objects.filter(username__iexact=username).first()


def profile_cache_key(username: str) -> str:
    return f"profile:{username.lower()}"


def profile_version_key(cache_key: str) -> str:
    """Changes on every invalidation; cached profiles carry the value they were read under."""
    return f"{cache_key}:ver"


def _verified_artist_links(user: User) -> list[dict]:
    """The public part of a user's verified links."""
    return list(
        ArtistLink.objects.filter(user=user, status=ArtistLink.Status.VERIFIED)
        .order_by("verified_at", "pk")
        .values("platform", "handle", "profile_url")
    )


def public_profile(username: str) -> dict | None:
    """The cacheable part of a profile (no viewer-specific fields), or None for unknown users."""
    key = profile_cache_key(username)
    version = _cache_get(profile_version_key(key))
    profile = _cache_get(key)
    if (
        profile is None
        or any(name not in profile for name in PROFILE_CACHE_ADDED_KEYS)
        or profile.get("cache_version") != version
    ):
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
            "is_verified_artist": user.is_verified_artist,
            "artist_links": _verified_artist_links(user),
            "date_joined": user.date_joined,
            "cache_version": version,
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


def blocked_accounts(user: User) -> list[User]:
    """The people `user` blocked, latest first. Only ever show these to `user`."""
    blocks = Block.objects.filter(blocker=user).select_related("blocked")
    return [block.blocked for block in blocks.order_by("-created_at", "-pk")]


def artist_links_for_owner(user: User) -> list[ArtistLink]:
    """Every link with its verification code. Only ever show these to `user`."""
    return list(ArtistLink.objects.filter(user=user).order_by("created_at", "pk"))
