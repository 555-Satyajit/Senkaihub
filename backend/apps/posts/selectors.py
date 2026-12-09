from datetime import UTC, datetime
from uuid import UUID

from django.core.cache import cache
from django.db.models import Q
from ninja.errors import HttpError

from apps.users.models import Follow

from .admin import CATEGORIES_CACHE_KEY
from .models import (
    CommentSoulShard,
    PollVote,
    Post,
    PostBookmark,
    PostCategory,
    PostComment,
    SoulShard,
)

CATEGORIES_CACHE_TTL = 300  # 5 minutes


def list_active_categories() -> list[PostCategory]:
    """Return active post categories ordered for display, cached in Valkey."""
    cached = cache.get(CATEGORIES_CACHE_KEY)
    if cached is not None:
        return cached
    categories = list(PostCategory.objects.filter(is_active=True).order_by("order", "name"))
    cache.set(CATEGORIES_CACHE_KEY, categories, CATEGORIES_CACHE_TTL)
    return categories


def _visibility_q(viewer) -> Q:
    """Private accounts' posts are only visible to themselves and approved followers."""
    if not viewer or not viewer.is_authenticated:
        return Q(author__is_private=False)
    following_ids = Follow.objects.filter(follower=viewer).values_list("following_id", flat=True)
    return Q(author__is_private=False) | Q(author=viewer) | Q(author_id__in=following_ids)


def _serialize_author(user) -> dict:
    return {
        "username": user.username,
        "display_name": getattr(user, "display_name", "") or user.username,
        "avatar_url": getattr(user, "avatar_url", "") or "",
    }


def _serialize_feed_post(
    post: Post,
    *,
    sharded_ids: set[int],
    bookmarked_ids: set[int],
    vote_map: dict[int, int],
) -> dict:
    return {
        "public_id": post.public_id,
        "author": _serialize_author(post.author),
        "title": post.title,
        "caption": post.caption,
        "category": post.category,
        "clan_name": post.clan_name,
        "image_url": post.image_url,
        "thumbnail_url": post.thumbnail_url,
        "blur_data_url": post.blur_data_url,
        "is_spoiler": post.is_spoiler,
        "spoiler_threshold": post.spoiler_threshold,
        "poll_duration": post.poll_duration,
        "poll_options": list(post.poll_options.all()),
        "likes_count": post.likes_count,
        "comments_count": post.comments_count,
        "views_count": post.views_count,
        "is_sharded": post.id in sharded_ids,
        "is_bookmarked": post.id in bookmarked_ids,
        "user_vote_option_id": vote_map.get(post.id),
        "created_at": post.created_at,
    }


def list_feed_posts(
    *,
    viewer,
    cursor: str | None = None,
    category_slug: str | None = None,
    clan_name: str | None = None,
    author_username: str | None = None,
    limit: int = 10,
) -> dict:
    """Return cursor-paginated feed posts with zero N+1 queries."""
    limit = max(1, min(limit, 30))
    qs = (
        Post.objects.filter(_visibility_q(viewer))
        .select_related("author", "category")
        .prefetch_related("poll_options")
        .distinct()
    )

    if category_slug:
        qs = qs.filter(category__slug=category_slug)
    if clan_name:
        qs = qs.filter(clan_name=clan_name)
    if author_username:
        qs = qs.filter(author__username=author_username)

    if cursor:
        try:
            ts_str, id_str = cursor.split("|", 1)
            cursor_dt = datetime.fromtimestamp(float(ts_str), tz=UTC)
            cursor_id = int(id_str)
            qs = qs.filter(Q(created_at__lt=cursor_dt) | Q(created_at=cursor_dt, id__lt=cursor_id))
        except (ValueError, TypeError) as exc:
            raise HttpError(400, "Invalid cursor.") from exc

    posts = list(qs.order_by("-created_at", "-id")[: limit + 1])
    has_more = len(posts) > limit
    posts = posts[:limit]

    next_cursor = None
    if has_more and posts:
        last = posts[-1]
        next_cursor = f"{last.created_at.timestamp()}|{last.id}"

    post_ids = [p.id for p in posts]
    sharded_ids: set[int] = set()
    bookmarked_ids: set[int] = set()
    vote_map: dict[int, int] = {}

    if viewer and viewer.is_authenticated and post_ids:
        sharded_ids = set(
            SoulShard.objects.filter(user=viewer, post_id__in=post_ids).values_list(
                "post_id", flat=True
            )
        )
        bookmarked_ids = set(
            PostBookmark.objects.filter(user=viewer, post_id__in=post_ids).values_list(
                "post_id", flat=True
            )
        )
        vote_map = dict(
            PollVote.objects.filter(user=viewer, post_id__in=post_ids).values_list(
                "post_id", "option_id"
            )
        )

    return {
        "items": [
            _serialize_feed_post(
                p, sharded_ids=sharded_ids, bookmarked_ids=bookmarked_ids, vote_map=vote_map
            )
            for p in posts
        ],
        "next_cursor": next_cursor,
    }


def get_post_detail(*, viewer, public_id: UUID) -> dict:
    """Return a single post with comments, enforcing private-account visibility (404 if hidden)."""
    post = (
        Post.objects.filter(_visibility_q(viewer), public_id=public_id)
        .select_related("author", "category")
        .prefetch_related("poll_options", "comments__author")
        .distinct()
        .first()
    )
    if post is None:
        raise HttpError(404, "Post not found.")

    sharded_ids: set[int] = set()
    bookmarked_ids: set[int] = set()
    vote_map: dict[int, int] = {}

    if viewer and viewer.is_authenticated:
        if SoulShard.objects.filter(user=viewer, post=post).exists():
            sharded_ids.add(post.id)
        if PostBookmark.objects.filter(user=viewer, post=post).exists():
            bookmarked_ids.add(post.id)
        vote = (
            PollVote.objects.filter(user=viewer, post=post)
            .values_list("option_id", flat=True)
            .first()
        )
        if vote is not None:
            vote_map[post.id] = vote

    data = _serialize_feed_post(
        post, sharded_ids=sharded_ids, bookmarked_ids=bookmarked_ids, vote_map=vote_map
    )
    data["comments"] = [
        serialize_comment(c)
        for c in post.comments.select_related("author", "reply_to", "reply_to__author").all()[:50]
    ]
    return data


def serialize_comment(c: PostComment, is_sharded: bool = False) -> dict:
    """Serialize a PostComment with optional WhatsApp-style reply_to preview."""
    reply_to_data = None
    if c.reply_to_id is not None and c.reply_to is not None:
        reply_to_data = {
            "id": c.reply_to.id,
            "author_username": c.reply_to.author.username,
            "content": "" if c.reply_to.is_deleted else c.reply_to.content[:120],
            "is_deleted": c.reply_to.is_deleted,
        }
    return {
        "id": c.id,
        "author": _serialize_author(c.author),
        "content": "" if c.is_deleted else c.content,
        "is_deleted": c.is_deleted,
        "edited_at": c.edited_at,
        "reply_count": c.reply_count,
        "like_count": c.like_count,
        "is_sharded": is_sharded,
        "reply_to": reply_to_data,
        "created_at": c.created_at,
    }


def list_post_comments(
    viewer,
    public_id: UUID,
    cursor: str | None = None,
    limit: int = 20,
) -> dict:
    """Return keyset-paginated comments for a post with short-TTL versioned caching."""
    import base64
    from datetime import datetime

    from django.core.cache import cache
    from django.db.models import Q

    from .services import _get_visible_post_or_404

    post = _get_visible_post_or_404(viewer, public_id)
    limit = max(1, min(limit, 50))
    ver = cache.get(f"post_comments_ver:{post.id}", 1)
    cache_key = f"post_comments:{post.id}:v{ver}:{cursor or 'start'}:{limit}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    qs = (
        PostComment.objects.filter(post=post)
        .select_related("author", "reply_to", "reply_to__author")
        .order_by("created_at", "id")
    )

    if cursor:
        try:
            raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
            ts_str, id_str = raw.rsplit("|", 1)
            cursor_ts = datetime.fromisoformat(ts_str)
            cursor_id = int(id_str)
            qs = qs.filter(Q(created_at__gt=cursor_ts) | Q(created_at=cursor_ts, id__gt=cursor_id))
        except (ValueError, UnicodeDecodeError) as exc:
            raise HttpError(400, "Invalid comment cursor.") from exc

    rows = list(qs[: limit + 1])
    has_more = len(rows) > limit
    page_rows = rows[:limit]

    from .services import _get_redis_client

    r = _get_redis_client()

    sharded_ids: set[int] = set()
    live_counts: dict[int, int] = {}
    is_authed = bool(viewer and getattr(viewer, "is_authenticated", False))

    if page_rows:
        db_missing_ids: list[int] = []
        if r is not None:
            for c in page_rows:
                ukey = f"shards:comment:{c.id}:users"
                if r.exists(ukey):
                    live_counts[c.id] = r.scard(ukey)
                    if is_authed and r.sismember(ukey, str(viewer.id)):
                        sharded_ids.add(c.id)
                else:
                    db_missing_ids.append(c.id)
        else:
            db_missing_ids = [c.id for c in page_rows]

        if is_authed and db_missing_ids:
            sharded_ids.update(
                CommentSoulShard.objects.filter(
                    user=viewer, comment_id__in=db_missing_ids
                ).values_list("comment_id", flat=True)
            )

    items = []
    for c in page_rows:
        serialized = serialize_comment(c, is_sharded=(c.id in sharded_ids))
        if c.id in live_counts:
            serialized["like_count"] = live_counts[c.id]
        items.append(serialized)

    next_cursor = None
    if has_more and rows[:limit]:
        last = rows[limit - 1]
        token = f"{last.created_at.isoformat()}|{last.id}"
        next_cursor = base64.urlsafe_b64encode(token.encode("utf-8")).decode("ascii")

    result = {"items": items, "next_cursor": next_cursor}
    cache.set(cache_key, result, timeout=15)
    return result
