from typing import Optional
from uuid import UUID

from django.core.cache import cache
from django.http import HttpRequest
from ninja import Router, Status
from ninja.security import django_auth

from .schemas import (
    BookmarkToggleOut,
    CommentCreateIn,
    CommentOut,
    CommentPageOut,
    CommentUpdateIn,
    PaginatedFeedOut,
    PollVoteIn,
    PollVoteOut,
    PostCategoryOut,
    PostCreateIn,
    PostDetailOut,
    PostOut,
    PostUpdateIn,
    ShardToggleOut,
)
from .selectors import (
    get_post_detail,
    list_active_categories,
    list_feed_posts,
    list_post_comments,
    serialize_comment,
)
from .services import (
    add_comment,
    create_post,
    delete_post,
    record_post_view,
    soft_delete_comment,
    toggle_bookmark,
    toggle_comment_soul_shard,
    toggle_soul_shard,
    update_comment,
    update_post,
    vote_poll,
)

router = Router(tags=["posts"])


@router.get("/categories", response=list[PostCategoryOut])
def get_categories(request: HttpRequest):
    """Return active admin-configured post categories."""
    return list_active_categories()


@router.get("/", response=PaginatedFeedOut)
def get_feed(
    request: HttpRequest,
    cursor: Optional[str] = None,
    category_slug: Optional[str] = None,
    clan_name: Optional[str] = None,
    author_username: Optional[str] = None,
    limit: int = 10,
):
    """Return cursor-paginated feed posts."""
    return list_feed_posts(
        viewer=request.user,
        cursor=cursor,
        category_slug=category_slug,
        clan_name=clan_name,
        author_username=author_username,
        limit=limit,
    )


@router.get("/{public_id}", response=PostDetailOut)
def get_post(request: HttpRequest, public_id: UUID):
    """Return a single post and its comments."""
    return get_post_detail(viewer=request.user, public_id=public_id)


@router.post("/", response={201: PostOut}, auth=django_auth)
def create_post_endpoint(request: HttpRequest, payload: PostCreateIn):
    """Create a new post (authenticated + CSRF + optional Idempotency-Key)."""
    idem_key = (request.headers.get("Idempotency-Key") or "").strip()
    cache_key = f"posts:idem:{request.user.id}:{idem_key}" if idem_key else None
    if cache_key:
        cached = cache.get(cache_key)
        if cached is not None:
            return Status(201, cached)

    post = create_post(request.user, payload)
    result = {
        "public_id": post.public_id,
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
        "created_at": post.created_at,
    }
    if cache_key:
        cache.set(cache_key, result, 60)
    return Status(201, result)


@router.post("/{public_id}/shard", response=ShardToggleOut, auth=django_auth)
def shard_post(request: HttpRequest, public_id: UUID):
    """Toggle Soul Shard on a post."""
    return toggle_soul_shard(request.user, public_id)


@router.post("/{public_id}/vote", response=PollVoteOut, auth=django_auth)
def vote_post_poll(request: HttpRequest, public_id: UUID, payload: PollVoteIn):
    """Cast or switch a poll vote on a post."""
    return vote_poll(request.user, public_id, payload.option_id)


@router.post("/{public_id}/bookmark", response=BookmarkToggleOut, auth=django_auth)
def bookmark_post(request: HttpRequest, public_id: UUID):
    """Toggle bookmark on a post."""
    return toggle_bookmark(request.user, public_id)


@router.get("/{public_id}/comments", response=CommentPageOut)
def get_post_comments(
    request: HttpRequest,
    public_id: UUID,
    cursor: str | None = None,
    limit: int = 20,
):
    """List cursor-paginated comments for a post."""
    return list_post_comments(request.user, public_id, cursor=cursor, limit=limit)


@router.post("/{public_id}/comments", response={201: CommentOut}, auth=django_auth)
def create_comment(request: HttpRequest, public_id: UUID, payload: CommentCreateIn):
    """Add a comment (or WhatsApp-style reply) to a post."""
    raw_key = request.headers.get("Idempotency-Key")
    idempotency_key = None
    if raw_key:
        try:
            idempotency_key = UUID(raw_key)
        except ValueError:
            pass
    c = add_comment(
        request.user,
        public_id,
        payload.content,
        reply_to_id=payload.reply_to_id,
        idempotency_key=idempotency_key,
    )
    return Status(201, serialize_comment(c))


@router.patch("/comments/{comment_id}", response=CommentOut, auth=django_auth)
def edit_comment(request: HttpRequest, comment_id: int, payload: CommentUpdateIn):
    """Edit an active comment owned by the authenticated user."""
    c = update_comment(request.user, comment_id, payload.content)
    return serialize_comment(c)


@router.delete("/comments/{comment_id}", response={204: None}, auth=django_auth)
def delete_comment(request: HttpRequest, comment_id: int):
    """Tombstone soft-delete a comment owned by the authenticated user."""
    soft_delete_comment(request.user, comment_id)
    return Status(204, None)


@router.post("/comments/{comment_id}/shard", response=ShardToggleOut, auth=django_auth)
def shard_comment(request: HttpRequest, comment_id: int):
    """Toggle a Soul Shard (like) on a comment."""
    return toggle_comment_soul_shard(request.user, comment_id)


@router.post("/{public_id}/view", response={204: None})
def track_post_view(request: HttpRequest, public_id: UUID):
    """Record a deduplicated (24h) post view."""
    ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")
    record_post_view(request.user, public_id, ip_address=ip)
    return Status(204, None)


@router.patch("/{public_id}", response=PostDetailOut, auth=django_auth)
def edit_post(request: HttpRequest, public_id: UUID, payload: PostUpdateIn):
    """Edit a post owned by the authenticated user."""
    update_post(request.user, public_id, payload)
    return get_post_detail(viewer=request.user, public_id=public_id)


@router.delete("/{public_id}", response={204: None}, auth=django_auth)
def remove_post(request: HttpRequest, public_id: UUID):
    """Delete a post owned by the authenticated user."""
    delete_post(request.user, public_id)
    return Status(204, None)
