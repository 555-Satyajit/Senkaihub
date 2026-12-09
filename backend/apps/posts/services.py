import hashlib
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import F
from django.db.models.functions import Greatest
from django.utils import timezone
from ninja.errors import HttpError

from .models import CommentSoulShard, PollOption, PollVote, Post, PostBookmark, PostCategory, PostComment, SoulShard
from .schemas import PostCreateIn, PostUpdateIn

ALLOWED_POLL_DURATIONS = {"1 day", "3 days", "7 days"}


def create_post(author, data: PostCreateIn) -> Post:
    """Validate and atomically create a Post (and optional PollOptions)."""
    title = data.title.strip()
    if not title or len(title) > 120:
        raise HttpError(422, "Title must be between 1 and 120 characters.")

    caption = data.caption.strip()
    if len(caption) > 2000:
        raise HttpError(422, "Caption must be 2000 characters or fewer.")

    image_url = (data.image_url or "").strip()
    thumbnail_url = (data.thumbnail_url or "").strip()
    r2_base = getattr(settings, "R2_PUBLIC_BASE_URL", "").rstrip("/\\")
    if image_url and r2_base and not image_url.startswith(r2_base):
        raise HttpError(400, "Image URL must belong to the configured media bucket.")
    if thumbnail_url and r2_base and not thumbnail_url.startswith(r2_base):
        raise HttpError(400, "Thumbnail URL must belong to the configured media bucket.")
    blur_data_url = (data.blur_data_url or "").strip()

    cleaned_poll_options: list[str] = []
    if data.poll_options is not None:
        cleaned_poll_options = [opt.strip() for opt in data.poll_options if opt.strip()]
        if cleaned_poll_options:
            if len(cleaned_poll_options) < 2 or len(cleaned_poll_options) > 4:
                raise HttpError(422, "Polls must have between 2 and 4 options.")
            if len(set(cleaned_poll_options)) != len(cleaned_poll_options):
                raise HttpError(422, "Poll options must be unique.")
            if any(len(opt) > 80 for opt in cleaned_poll_options):
                raise HttpError(422, "Each poll option must be 80 characters or fewer.")
            if data.poll_duration not in ALLOWED_POLL_DURATIONS:
                raise HttpError(422, "Invalid poll duration.")

    if not caption and not image_url and not cleaned_poll_options:
        raise HttpError(422, "Post must include a caption, an image, or a poll.")

    category = PostCategory.objects.filter(slug=data.category_slug, is_active=True).first()
    if category is None:
        raise HttpError(400, "Invalid or inactive post category.")

    spoiler_threshold = ""
    if data.is_spoiler:
        spoiler_threshold = data.spoiler_threshold.strip()
        if not spoiler_threshold or len(spoiler_threshold) > 60:
            raise HttpError(422, "Spoiler threshold is required when spoiler blur is enabled.")

    clan_name = (data.clan_name or "").strip()[:80]
    poll_duration = data.poll_duration if cleaned_poll_options else ""

    with transaction.atomic():
        post = Post.objects.create(
            author=author,
            clan_name=clan_name,
            category=category,
            title=title,
            caption=caption,
            image_url=image_url,
            thumbnail_url=thumbnail_url,
            blur_data_url=blur_data_url,
            is_spoiler=data.is_spoiler,
            spoiler_threshold=spoiler_threshold,
            poll_duration=poll_duration,
        )
        if cleaned_poll_options:
            PollOption.objects.bulk_create([
                PollOption(post=post, text=text, order=idx)
                for idx, text in enumerate(cleaned_poll_options)
            ])

    return post


def _get_visible_post_or_404(user, public_id: UUID) -> Post:
    from .selectors import _visibility_q

    post = Post.objects.filter(_visibility_q(user), public_id=public_id).first()
    if post is None:
        raise HttpError(404, "Post not found.")
    return post


def _get_redis_client():
    """Return raw redis/valkey client if configured, else None (e.g. LocMemCache in tests)."""
    try:
        if hasattr(cache, "_cache") and hasattr(cache._cache, "get_client"):
            return cache._cache.get_client()
        from django_redis import get_redis_connection
        return get_redis_connection("default")
    except Exception:
        return None


def toggle_soul_shard(user, public_id: UUID) -> dict:
    """Toggle a user's Soul Shard using Valkey write-behind (zero DB row locks on hot path)."""
    post = _get_visible_post_or_404(user, public_id)
    r = _get_redis_client()
    if r is None:
        with transaction.atomic():
            shard, created = SoulShard.objects.get_or_create(post=post, user=user)
            if created:
                Post.objects.filter(pk=post.pk).update(likes_count=F("likes_count") + 1)
                sharded = True
            else:
                shard.delete()
                Post.objects.filter(pk=post.pk, likes_count__gt=0).update(likes_count=F("likes_count") - 1)
                sharded = False
            post.refresh_from_db(fields=["likes_count"])
        return {"sharded": sharded, "likes_count": post.likes_count}

    users_key = f"shards:post:{post.id}:users"
    dirty_key = "shards:dirty_posts"

    if not r.exists(users_key):
        existing_ids = list(SoulShard.objects.filter(post=post).values_list("user_id", flat=True))
        if existing_ids:
            r.sadd(users_key, *[str(uid) for uid in existing_ids])

    uid_str = str(user.id)
    if r.sismember(users_key, uid_str):
        r.srem(users_key, uid_str)
        sharded = False
    else:
        r.sadd(users_key, uid_str)
        sharded = True

    r.sadd(dirty_key, str(post.id))
    likes_count = int(r.scard(users_key))
    return {"sharded": sharded, "likes_count": likes_count}


def vote_poll(user, public_id: UUID, option_id: int) -> dict:
    """Atomically cast or switch a user's vote on a post's poll."""
    post = _get_visible_post_or_404(user, public_id)
    option = PollOption.objects.filter(id=option_id, post=post).first()
    if option is None:
        raise HttpError(404, "Poll option not found.")

    with transaction.atomic():
        existing = PollVote.objects.select_for_update().filter(post=post, user=user).first()
        if existing is None:
            PollVote.objects.create(post=post, option=option, user=user)
            PollOption.objects.filter(pk=option.pk).update(votes_count=F("votes_count") + 1)
        elif existing.option_id != option.id:
            PollOption.objects.filter(pk=existing.option_id, votes_count__gt=0).update(
                votes_count=F("votes_count") - 1
            )
            existing.option = option
            existing.save(update_fields=["option"])
            PollOption.objects.filter(pk=option.pk).update(votes_count=F("votes_count") + 1)

    options = list(PollOption.objects.filter(post=post).order_by("order", "id"))
    total_votes = sum(o.votes_count for o in options)
    return {"option_id": option.id, "total_votes": total_votes, "options": options}


def toggle_bookmark(user, public_id: UUID) -> dict:
    """Atomically toggle a user's bookmark on a post."""
    post = _get_visible_post_or_404(user, public_id)
    with transaction.atomic():
        bm, created = PostBookmark.objects.get_or_create(post=post, user=user)
        if not created:
            bm.delete()
            return {"bookmarked": False}
    return {"bookmarked": True}


COMMENT_RATE_LIMIT = 10
COMMENT_RATE_WINDOW_SECONDS = 60
COMMENT_DUP_COOLDOWN_SECONDS = 60


def check_comment_rate_limit(user_id: int) -> None:
    """Enforce a per-user comment rate limit (10 comments / 60s) via Valkey/cache."""
    key = f"comment_rl:{user_id}"
    if cache.add(key, 1, timeout=COMMENT_RATE_WINDOW_SECONDS):
        return
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=COMMENT_RATE_WINDOW_SECONDS)
        return
    if count > COMMENT_RATE_LIMIT:
        raise HttpError(429, "You are commenting too fast. Please wait a moment.")


def check_duplicate_comment_content(user_id: int, post_id: int, content: str) -> None:
    """Block identical normalized comment text on the same post within 60s."""
    normalized = " ".join(content.lower().split())
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    key = f"comment_dup:{user_id}:{post_id}:{digest}"
    if not cache.add(key, 1, timeout=COMMENT_DUP_COOLDOWN_SECONDS):
        raise HttpError(429, "Duplicate comment detected. Please wait before posting the same comment again.")


def _bump_post_comments_cache_version(post_id: int) -> None:
    """Increment the per-post comment cache version key so stale pages are bypassed."""
    ver_key = f"post_comments_ver:{post_id}"
    try:
        cache.incr(ver_key)
    except ValueError:
        cache.set(ver_key, 2, timeout=None)


def add_comment(
    user,
    public_id: UUID,
    content: str,
    reply_to_id: int | None = None,
    idempotency_key: UUID | None = None,
) -> PostComment:
    """Atomically add a comment (with optional WhatsApp-style reply_to) and update counters."""
    text = content.strip()
    if not text or len(text) > 1000:
        raise HttpError(422, "Comment must be between 1 and 1000 characters.")

    post = _get_visible_post_or_404(user, public_id)

    if idempotency_key is not None:
        existing = PostComment.objects.filter(author=user, idempotency_key=idempotency_key).first()
        if existing is not None:
            return existing

    check_comment_rate_limit(user.id)
    check_duplicate_comment_content(user.id, post.id, text)

    try:
        with transaction.atomic():
            if idempotency_key is not None:
                existing = PostComment.objects.filter(author=user, idempotency_key=idempotency_key).first()
                if existing is not None:
                    return existing

            if reply_to_id is not None:
                parent = (
                    PostComment.objects.select_for_update()
                    .only("id", "post_id", "is_deleted")
                    .filter(id=reply_to_id, post_id=post.id)
                    .first()
                )
                if parent is None:
                    raise HttpError(404, "Parent comment not found on this post.")
                if parent.is_deleted:
                    raise HttpError(409, "Cannot reply to a deleted comment.")

            comment = PostComment.objects.create(
                post=post,
                author=user,
                reply_to_id=reply_to_id,
                content=text,
                idempotency_key=idempotency_key,
            )

            if reply_to_id is not None:
                PostComment.objects.filter(pk=reply_to_id).update(reply_count=F("reply_count") + 1)

            Post.objects.filter(pk=post.pk).update(comments_count=F("comments_count") + 1)
    except IntegrityError:
        if idempotency_key is not None:
            existing = PostComment.objects.filter(author=user, idempotency_key=idempotency_key).first()
            if existing is not None:
                return existing
        raise

    _bump_post_comments_cache_version(post.id)
    return comment


def update_comment(user, comment_id: int, content: str) -> PostComment:
    """Conditionally edit an active comment owned by the user within the 15-minute window."""
    text = content.strip()
    if not text or len(text) > 1000:
        raise HttpError(422, "Comment must be between 1 and 1000 characters.")

    now = timezone.now()
    cutoff = now - timedelta(minutes=15)
    updated = PostComment.objects.filter(
        id=comment_id,
        author=user,
        is_deleted=False,
        created_at__gte=cutoff,
    ).update(
        content=text,
        edited_at=now,
    )
    if updated == 0:
        exists = PostComment.objects.filter(id=comment_id, author=user, is_deleted=False).exists()
        if exists:
            raise HttpError(403, "Edit window (15 minutes) has expired.")
        raise HttpError(404, "Comment not found.")

    comment = PostComment.objects.select_related("author", "reply_to", "reply_to__author").get(id=comment_id)
    _bump_post_comments_cache_version(comment.post_id)
    return comment

    comment = PostComment.objects.select_related("author", "reply_to", "reply_to__author").get(id=comment_id)
    _bump_post_comments_cache_version(comment.post_id)


def toggle_comment_soul_shard(user, comment_id: int) -> dict:
    """Toggle a user's Soul Shard on a comment using Valkey write-behind (DB fallback if no Redis)."""
    comment = (
        PostComment.objects.only("id", "post_id", "is_deleted", "like_count")
        .filter(id=comment_id, is_deleted=False)
        .first()
    )
    if comment is None:
        raise HttpError(404, "Comment not found.")

    r = _get_redis_client()
    if r is None:
        with transaction.atomic():
            shard, created = CommentSoulShard.objects.get_or_create(comment=comment, user=user)
            if created:
                PostComment.objects.filter(pk=comment.id).update(like_count=F("like_count") + 1)
                sharded = True
            else:
                shard.delete()
                PostComment.objects.filter(pk=comment.id).update(
                    like_count=Greatest(F("like_count") - 1, 0)
                )
                sharded = False
            likes_count = (
                PostComment.objects.filter(pk=comment.id).values_list("like_count", flat=True).get()
            )
        _bump_post_comments_cache_version(comment.post_id)
        return {"sharded": sharded, "likes_count": likes_count}

    users_key = f"shards:comment:{comment.id}:users"
    dirty_key = "shards:dirty_comments"

    if not r.exists(users_key):
        existing_ids = list(
            CommentSoulShard.objects.filter(comment_id=comment.id).values_list("user_id", flat=True)
        )
        if existing_ids:
            r.sadd(users_key, *[str(uid) for uid in existing_ids])

    uid_str = str(user.id)
    if r.sismember(users_key, uid_str):
        r.srem(users_key, uid_str)
        sharded = False
    else:
        r.sadd(users_key, uid_str)
        sharded = True

    r.sadd(dirty_key, str(comment.id))
    likes_count = r.scard(users_key)
    _bump_post_comments_cache_version(comment.post_id)
    return {"sharded": sharded, "likes_count": likes_count}


def record_post_view(user, public_id: UUID, ip_address: str = "") -> None:
    """Record a deduplicated (24h) post view using Valkey write-behind."""
    post = _get_visible_post_or_404(user, public_id)
    if user and getattr(user, "is_authenticated", False):
        viewer_key = f"u:{user.id}"
    else:
        ip_hash = hashlib.sha256((ip_address or "anon").encode("utf-8")).hexdigest()[:16]
        viewer_key = f"ip:{ip_hash}"

    r = _get_redis_client()
    if r is None:
        dedup_key = f"view:{post.id}:{viewer_key}"
        if cache.add(dedup_key, 1, timeout=86400):
            Post.objects.filter(pk=post.pk).update(views_count=F("views_count") + 1)
        return

    dedup_key = f"view:{post.id}:{viewer_key}"
    if r.set(dedup_key, "1", nx=True, ex=86400):
        r.incr(f"views:post:{post.id}:delta")
        r.sadd("views:dirty_posts", str(post.id))


def update_post(user, public_id: UUID, data: PostUpdateIn) -> Post:
    """Edit a post's title, caption, or spoiler flag (author-only)."""
    post = Post.objects.filter(public_id=public_id, author=user).first()
    if post is None:
        raise HttpError(404, "Post not found.")

    update_fields: list[str] = []
    if data.title is not None:
        title = data.title.strip()
        if not title or len(title) > 120:
            raise HttpError(422, "Title must be between 1 and 120 characters.")
        post.title = title
        update_fields.append("title")

    if data.caption is not None:
        caption = data.caption.strip()
        if len(caption) > 2000:
            raise HttpError(422, "Caption must be at most 2000 characters.")
        post.caption = caption
        update_fields.append("caption")

    if data.is_spoiler is not None:
        post.is_spoiler = data.is_spoiler
        update_fields.append("is_spoiler")

    if update_fields:
        update_fields.append("updated_at")
        post.save(update_fields=update_fields)
    return post


def delete_post(user, public_id: UUID) -> None:
    """Delete a post owned by the authenticated user."""
    deleted, _ = Post.objects.filter(public_id=public_id, author=user).delete()
    if deleted == 0:
        raise HttpError(404, "Post not found.")
    return comment


def soft_delete_comment(user, comment_id: int) -> None:
    """Tombstone-delete a comment atomically and decrement Post.comments_count safely."""
    now = timezone.now()
    with transaction.atomic():
        comment = (
            PostComment.objects.select_for_update()
            .only("id", "post_id", "author_id", "is_deleted")
            .filter(id=comment_id, author=user, is_deleted=False)
            .first()
        )
        if comment is None:
            raise HttpError(404, "Comment not found.")

        PostComment.objects.filter(pk=comment.id).update(
            is_deleted=True,
            deleted_at=now,
            content="",
        )
        Post.objects.filter(pk=comment.post_id).update(
            comments_count=Greatest(F("comments_count") - 1, 0)
        )

    _bump_post_comments_cache_version(comment.post_id)


def toggle_comment_soul_shard(user, comment_id: int) -> dict:
    """Toggle a user's Soul Shard on a comment using Valkey write-behind (DB fallback if no Redis)."""
    comment = (
        PostComment.objects.only("id", "post_id", "is_deleted", "like_count")
        .filter(id=comment_id, is_deleted=False)
        .first()
    )
    if comment is None:
        raise HttpError(404, "Comment not found.")

    r = _get_redis_client()
    if r is None:
        with transaction.atomic():
            shard, created = CommentSoulShard.objects.get_or_create(comment=comment, user=user)
            if created:
                PostComment.objects.filter(pk=comment.id).update(like_count=F("like_count") + 1)
                sharded = True
            else:
                shard.delete()
                PostComment.objects.filter(pk=comment.id).update(
                    like_count=Greatest(F("like_count") - 1, 0)
                )
                sharded = False
            likes_count = (
                PostComment.objects.filter(pk=comment.id).values_list("like_count", flat=True).get()
            )
        _bump_post_comments_cache_version(comment.post_id)
        return {"sharded": sharded, "likes_count": likes_count}

    users_key = f"shards:comment:{comment.id}:users"
    dirty_key = "shards:dirty_comments"

    if not r.exists(users_key):
        existing_ids = list(
            CommentSoulShard.objects.filter(comment_id=comment.id).values_list("user_id", flat=True)
        )
        if existing_ids:
            r.sadd(users_key, *[str(uid) for uid in existing_ids])

    uid_str = str(user.id)
    if r.sismember(users_key, uid_str):
        r.srem(users_key, uid_str)
        sharded = False
    else:
        r.sadd(users_key, uid_str)
        sharded = True

    r.sadd(dirty_key, str(comment.id))
    likes_count = r.scard(users_key)
    _bump_post_comments_cache_version(comment.post_id)
    return {"sharded": sharded, "likes_count": likes_count}


def record_post_view(user, public_id: UUID, ip_address: str = "") -> None:
    """Record a deduplicated (24h) post view using Valkey write-behind."""
    post = _get_visible_post_or_404(user, public_id)
    if user and getattr(user, "is_authenticated", False):
        viewer_key = f"u:{user.id}"
    else:
        ip_hash = hashlib.sha256((ip_address or "anon").encode("utf-8")).hexdigest()[:16]
        viewer_key = f"ip:{ip_hash}"

    r = _get_redis_client()
    if r is None:
        dedup_key = f"view:{post.id}:{viewer_key}"
        if cache.add(dedup_key, 1, timeout=86400):
            Post.objects.filter(pk=post.pk).update(views_count=F("views_count") + 1)
        return

    dedup_key = f"view:{post.id}:{viewer_key}"
    if r.set(dedup_key, "1", nx=True, ex=86400):
        r.incr(f"views:post:{post.id}:delta")
        r.sadd("views:dirty_posts", str(post.id))


def update_post(user, public_id: UUID, data: PostUpdateIn) -> Post:
    """Edit a post's title, caption, or spoiler flag (author-only)."""
    post = Post.objects.filter(public_id=public_id, author=user).first()
    if post is None:
        raise HttpError(404, "Post not found.")

    update_fields: list[str] = []
    if data.title is not None:
        title = data.title.strip()
        if not title or len(title) > 120:
            raise HttpError(422, "Title must be between 1 and 120 characters.")
        post.title = title
        update_fields.append("title")

    if data.caption is not None:
        caption = data.caption.strip()
        if len(caption) > 2000:
            raise HttpError(422, "Caption must be at most 2000 characters.")
        post.caption = caption
        update_fields.append("caption")

    if data.is_spoiler is not None:
        post.is_spoiler = data.is_spoiler
        update_fields.append("is_spoiler")

    if update_fields:
        update_fields.append("updated_at")
        post.save(update_fields=update_fields)
    return post


def delete_post(user, public_id: UUID) -> None:
    """Delete a post owned by the authenticated user."""
    deleted, _ = Post.objects.filter(public_id=public_id, author=user).delete()
    if deleted == 0:
        raise HttpError(404, "Post not found.")
