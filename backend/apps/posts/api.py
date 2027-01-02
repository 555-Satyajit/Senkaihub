import contextlib
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Status
from ninja.throttling import BaseThrottle, UserRateThrottle

from apps.users.visibility import hidden_among
from common.auth import onboarded_auth, viewer_of
from common.errors import ErrorOut
from common.ip_hash import hash_ip

from .apex_selectors import get_hall_of_fame, list_gallery, list_hof_periods
from .apex_services import GalleryLane
from .proof_services import latest_proof, submit_proof
from .schemas import (
    ApexGalleryOut,
    ApexPeriodType,
    BookmarkToggleOut,
    CommentCreateIn,
    CommentOut,
    CommentPageOut,
    CommentUpdateIn,
    HallOfFameOut,
    HofPeriodPageOut,
    PaginatedFeedOut,
    PollVoteIn,
    PollVoteOut,
    PostCategoryOut,
    PostCreateIn,
    PostDetailOut,
    PostOut,
    PostUpdateIn,
    ProofIn,
    ProofOut,
    ProofStateOut,
    ShardToggleOut,
)
from .selectors import (
    get_post_detail,
    list_active_categories,
    list_feed_posts,
    list_post_comments,
    list_saved_posts,
    serialize_comment,
    serialize_post_clan,
)
from .services import (
    add_comment,
    create_post_once,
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
    cursor: str | None = None,
    category_slug: str | None = None,
    clan: str | None = None,
    author_username: str | None = None,
    limit: int = 10,
):
    """Return cursor-paginated feed posts. `clan` is a slug."""
    return list_feed_posts(
        viewer=viewer_of(request),
        cursor=cursor,
        category_slug=category_slug,
        clan_slug=clan,
        author_username=author_username,
        limit=limit,
    )


@router.get(
    "/saved",
    response={200: PaginatedFeedOut, 400: ErrorOut, 401: ErrorOut, 403: ErrorOut},
    auth=onboarded_auth,
)
def get_saved_posts(request: HttpRequest, cursor: str | None = None):
    """The caller's own saved posts, the latest saved first."""
    return list_saved_posts(request.auth, cursor)


@router.get("/apex/gallery", response=ApexGalleryOut)
def get_apex_gallery(
    request: HttpRequest,
    category: str = "all",
    lane: GalleryLane = "trending",
    cursor: str | None = None,
    limit: int = 20,
):
    """Return paginated Apex Art Gallery posts and the Category of the Week spotlight."""
    return list_gallery(
        viewer=viewer_of(request),
        category=category,
        lane=lane,
        cursor=cursor,
        limit=limit,
    )


@router.get("/apex/hall-of-fame", response=HallOfFameOut)
def get_apex_hall_of_fame(
    request: HttpRequest,
    period_type: ApexPeriodType = "weekly",
    period_key: str | None = None,
    scope: str = "all",
):
    """Return one closed period's Hall of Fame winners (the latest closed period by default)."""
    return get_hall_of_fame(
        viewer=viewer_of(request), period_type=period_type, period_key=period_key, scope=scope
    )


@router.get("/apex/hall-of-fame/periods", response=HofPeriodPageOut)
def get_apex_hall_of_fame_periods(
    request: HttpRequest,
    period_type: ApexPeriodType = "weekly",
    scope: str = "all",
    cursor: str | None = None,
    limit: int = 20,
):
    """List periods that have Hall of Fame winners, newest first."""
    return list_hof_periods(period_type=period_type, scope=scope, cursor=cursor, limit=limit)


@router.get("/{public_id}", response={200: PostDetailOut, 403: ErrorOut, 404: ErrorOut})
def get_post(request: HttpRequest, public_id: UUID):
    """Return a single post and its comments. 403 is `vault_locked`, for clan members only."""
    return get_post_detail(viewer=viewer_of(request), public_id=public_id)


@router.post("/", response={201: PostOut}, auth=onboarded_auth)
def create_post_endpoint(request: HttpRequest, payload: PostCreateIn):
    """Create a new post (authenticated + CSRF + optional Idempotency-Key)."""
    post = create_post_once(
        request.user, payload, idempotency_key=request.headers.get("Idempotency-Key") or ""
    )
    return Status(
        201,
        {
            "public_id": post.public_id,
            "title": post.title,
            "caption": post.caption,
            "category": post.category,
            "clan": serialize_post_clan(post),
            "audience": post.audience,
            "vault_id": post.vault_id,
            "unlock_unit": post.unlock_unit,
            "image_url": post.image_url,
            "thumbnail_url": post.thumbnail_url,
            "blur_data_url": post.blur_data_url,
            "is_spoiler": post.is_spoiler,
            "include_in_gallery": post.include_in_gallery,
            "provenance": post.provenance,
            "source_url": post.source_url,
            "spoiler_threshold": post.spoiler_threshold,
            "poll_duration": post.poll_duration,
            "poll_options": list(post.poll_options.all()),
            "created_at": post.created_at,
        },
    )


@router.post("/{public_id}/shard", response=ShardToggleOut, auth=onboarded_auth)
def shard_post(request: HttpRequest, public_id: UUID):
    """Toggle Soul Shard on a post."""
    # Same proxy-aware client-IP rule as track_post_view; only the keyed hash is stored.
    ip = BaseThrottle().get_ident(request) or ""
    return toggle_soul_shard(request.user, public_id, ip_hash=hash_ip(ip))


@router.post("/{public_id}/vote", response=PollVoteOut, auth=onboarded_auth)
def vote_post_poll(request: HttpRequest, public_id: UUID, payload: PollVoteIn):
    """Cast or switch a poll vote on a post."""
    return vote_poll(request.user, public_id, payload.option_id)


@router.post("/{public_id}/bookmark", response=BookmarkToggleOut, auth=onboarded_auth)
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
    return list_post_comments(viewer_of(request), public_id, cursor=cursor, limit=limit)


@router.post("/{public_id}/comments", response={201: CommentOut}, auth=onboarded_auth)
def create_comment(request: HttpRequest, public_id: UUID, payload: CommentCreateIn):
    """Add a comment (or WhatsApp-style reply) to a post."""
    raw_key = request.headers.get("Idempotency-Key")
    idempotency_key = None
    if raw_key:
        with contextlib.suppress(ValueError):
            idempotency_key = UUID(raw_key)
    c = add_comment(
        request.user,
        public_id,
        payload.content,
        reply_to_id=payload.reply_to_id,
        idempotency_key=idempotency_key,
    )
    return Status(201, serialize_comment(c))


@router.patch("/comments/{comment_id}", response=CommentOut, auth=onboarded_auth)
def edit_comment(request: HttpRequest, comment_id: int, payload: CommentUpdateIn):
    """Edit an active comment owned by the authenticated user."""
    c = update_comment(request.user, comment_id, payload.content)
    return serialize_comment(c, hidden_among(request.user, [c.reply_to and c.reply_to.author_id]))


@router.delete("/comments/{comment_id}", response={204: None}, auth=onboarded_auth)
def delete_comment(request: HttpRequest, comment_id: int):
    """Tombstone soft-delete a comment owned by the authenticated user."""
    soft_delete_comment(request.user, comment_id)
    return Status(204, None)


@router.post("/comments/{comment_id}/shard", response=ShardToggleOut, auth=onboarded_auth)
def shard_comment(request: HttpRequest, comment_id: int):
    """Toggle a Soul Shard (like) on a comment."""
    return toggle_comment_soul_shard(request.user, comment_id)


@router.post("/{public_id}/view", response={204: None}, throttle=[UserRateThrottle("60/m")])
def track_post_view(request: HttpRequest, public_id: UUID):
    """Record a deduplicated (24h) post view."""
    # Same client-IP rule as the throttle: X-Forwarded-For is only read behind
    # NINJA_NUM_PROXIES trusted proxies, so clients cannot pick their own IP.
    ip = BaseThrottle().get_ident(request) or ""
    record_post_view(viewer_of(request), public_id, ip_address=ip)
    return Status(204, None)


@router.patch("/{public_id}", response=PostDetailOut, auth=onboarded_auth)
def edit_post(request: HttpRequest, public_id: UUID, payload: PostUpdateIn):
    """Edit a post owned by the authenticated user."""
    update_post(request.user, public_id, payload)
    return get_post_detail(viewer=request.user, public_id=public_id)


@router.delete("/{public_id}", response={204: None}, auth=onboarded_auth)
def remove_post(request: HttpRequest, public_id: UUID):
    """Delete a post owned by the authenticated user."""
    delete_post(request.user, public_id)
    return Status(204, None)


@router.post(
    "/{public_id}/proof",
    response={
        201: ProofOut,
        400: ErrorOut,
        401: ErrorOut,
        404: ErrorOut,
        409: ErrorOut,
        422: ErrorOut,
    },
    auth=onboarded_auth,
)
def submit_post_proof(request: HttpRequest, public_id: UUID, payload: ProofIn):
    """Send private process images that show the post is the author's own work."""
    proof = submit_proof(request.user, public_id, upload_ids=payload.upload_ids, note=payload.note)
    return Status(201, proof)


@router.get(
    "/{public_id}/proof",
    response={200: ProofStateOut, 401: ErrorOut, 404: ErrorOut},
    auth=onboarded_auth,
)
def get_post_proof(request: HttpRequest, public_id: UUID):
    """The state of the newest proof of the author's own post."""
    return {"proof": latest_proof(request.user, public_id)}
