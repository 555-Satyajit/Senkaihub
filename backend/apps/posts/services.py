import hashlib
import logging
from datetime import timedelta
from functools import partial
from uuid import UUID, uuid4

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import F
from django.db.models.functions import Greatest
from django.utils import timezone
from ninja.errors import HttpError

from apps.clans import access as clan_access
from apps.clans.models import Clan, ClanVault
from apps.clans.vault_access import open_vault
from apps.flags.decorators import check_feature
from apps.media.services import claim_post_upload, post_image_urls
from apps.moderation.models import IntegritySignal
from apps.moderation.services import attach_upload_signals, record_signal
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.tracker.selectors import highest_unit, unit_name
from apps.users.services import recompute_shards_earned
from apps.users.visibility import not_hidden_q
from common.errors import RuleViolation
from common.external_url import validate_external_url
from common.ip_hash import hash_ip

from . import shard_store
from .apex_keys import APEX_GALLERY_CACHE_VER_KEY, GALLERY_LANES, gallery_zset_key
from .apex_status import is_apex_banned, shard_counts_for_apex
from .models import (
    CommentSoulShard,
    PollOption,
    PollVote,
    Post,
    PostBookmark,
    PostCategory,
    PostComment,
    SoulShard,
)
from .schemas import PostCreateIn, PostUpdateIn

logger = logging.getLogger(__name__)

ALLOWED_POLL_DURATIONS = {"1 day", "3 days", "7 days"}
POLL_DURATION_DAYS = {"1 day": 1, "3 days": 3, "7 days": 7}
POST_IDEMPOTENCY_TTL = 24 * 60 * 60  # seconds a replayed Idempotency-Key returns the same post
POST_IDEMPOTENCY_LOCK_TTL = 30
MAX_APEX_REASON = 200
AI_CONFLICT_HOLD_REASON = "ai_metadata_conflict"


def _clean_source_url(raw: str, provenance: str) -> str:
    """Validate a post's source link: a public http(s) URL that isn't on our own hosts."""
    url = raw.strip()
    if not url:
        if provenance == Post.Provenance.REPOST:
            raise RuleViolation(
                "source_url_required", "Reposts need a link to the original.", status=422
            )
        return ""
    validate_external_url(url, status=422)
    return url


def _validate_gallery_opt_in(
    author, category: PostCategory, image_url: str, provenance: str
) -> None:
    """Entering the gallery takes an author who isn't banned and an eligible, non-repost image."""
    if is_apex_banned(author):
        raise RuleViolation(
            "apex_banned", "You can't enter posts into The Apex right now.", status=403
        )
    _validate_gallery_post(category, image_url, provenance)


def _validate_gallery_post(category: PostCategory, image_url: str, provenance: str) -> None:
    """A gallery post needs an image, an eligible category and a provenance that may compete."""
    if provenance == Post.Provenance.REPOST:
        raise RuleViolation("gallery_repost", "Reposts can't enter the Apex Gallery.", status=422)
    if not category.is_active or not category.is_gallery_eligible or not image_url:
        raise RuleViolation(
            "gallery_not_eligible",
            "Only image posts in Apex Gallery categories can enter the gallery.",
            status=422,
        )
    if provenance != Post.Provenance.ORIGINAL and not category.is_ai_category:
        raise RuleViolation(
            "gallery_ai_category",
            "AI work can enter the Apex Gallery only in AI categories.",
            status=422,
        )


def _clan_only_not_in_gallery() -> RuleViolation:
    return RuleViolation(
        "clan_only_not_in_gallery", "Members-only posts can't enter the Apex Gallery."
    )


def _destination_clan(author, data: PostCreateIn) -> Clan | None:
    """The clan a new post goes to: one the author is in, or None for the public feed."""
    slug = (data.clan_slug or "").strip()
    if not slug:
        if data.audience == Post.Audience.CLAN:
            raise RuleViolation("clan_required", "Pick a clan for a members-only post.")
        return None
    # Not locked: leaving a moment later changes nothing about a post that was allowed.
    clan, membership = clan_access.visible_clan(slug, author)
    clan_access.require_member(membership)
    clan_access.require_active(clan)
    return clan


def _check_unlock_unit(vault: ClanVault, unit: int | None) -> None:
    highest, name = highest_unit(vault.series), unit_name(vault.series.kind)
    if unit is None or not 1 <= unit <= highest:
        raise RuleViolation(
            "invalid_unlock_unit",
            f"Enter the {name} after which this is safe, from 1 to {highest}.",
            field="unlock_unit",
        )


def _destination_vault(author, data: PostCreateIn) -> ClanVault | None:
    """The spoiler vault a new post goes to, if any. It brings its own clan and audience."""
    if data.vault_id is None:
        if data.unlock_unit is not None:
            raise RuleViolation(
                "invalid_unlock_unit", "Only posts in a vault unlock.", field="unlock_unit"
            )
        return None
    check_feature("clans.vaults")
    vault = open_vault(data.vault_id, author)
    clan_access.require_active(vault.clan)
    slug = (data.clan_slug or "").strip()
    wrong_audience = "audience" in data.model_fields_set and data.audience != Post.Audience.CLAN
    if (slug and slug != vault.clan.slug) or wrong_audience:
        raise RuleViolation(
            "vault_mismatch", "A post in a vault is for the members of that vault's clan."
        )
    _check_unlock_unit(vault, data.unlock_unit)
    return vault


@transaction.atomic
def create_post(author, data: PostCreateIn, *, sealed_for: Clan | None = None) -> Post:
    """Validate and atomically create a Post (and optional PollOptions).

    All of it is one transaction, so a post that fails validation doesn't use up its upload.
    `sealed_for` is for war entries only: the clan that the caller has checked the author is in.
    """
    title = data.title.strip()
    if not title or len(title) > 120:
        raise HttpError(422, "Title must be between 1 and 120 characters.")

    caption = data.caption.strip()
    if len(caption) > 2000:
        raise HttpError(422, "Caption must be 2000 characters or fewer.")

    if sealed_for is not None:
        vault, clan, audience = None, sealed_for, Post.Audience.SEALED
    else:
        vault = _destination_vault(author, data)
        clan = vault.clan if vault else _destination_clan(author, data)
        audience = Post.Audience.CLAN if vault else data.audience
    if data.include_in_gallery and audience != Post.Audience.PUBLIC:
        raise _clan_only_not_in_gallery()

    upload = None
    image = {"image_url": "", "thumbnail_url": "", "blur_data_url": ""}
    if data.image_upload_id is not None:
        upload = claim_post_upload(author, data.image_upload_id)
        image = post_image_urls(upload)
    image_url = image["image_url"]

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

    if data.include_in_gallery:
        _validate_gallery_opt_in(author, category, image_url, data.provenance)

    spoiler_threshold = ""
    if data.is_spoiler:
        spoiler_threshold = data.spoiler_threshold.strip()
        if not spoiler_threshold or len(spoiler_threshold) > 60:
            raise HttpError(422, "Spoiler threshold is required when spoiler blur is enabled.")

    provenance = Post.Provenance(data.provenance)
    source_url = _clean_source_url(data.source_url, provenance)

    poll_duration = data.poll_duration if cleaned_poll_options else ""

    post = Post.objects.create(
        author=author,
        clan=clan,
        audience=audience,
        vault=vault,
        unlock_unit=data.unlock_unit,
        category=category,
        title=title,
        caption=caption,
        **image,
        image_upload=upload,
        is_spoiler=data.is_spoiler,
        include_in_gallery=data.include_in_gallery,
        provenance=provenance,
        source_url=source_url,
        spoiler_threshold=spoiler_threshold,
        poll_duration=poll_duration,
    )
    if upload is not None:
        attach_upload_signals(upload, post)
        if upload.ai_metadata and provenance == Post.Provenance.ORIGINAL:
            _hold_ai_conflict(post, upload)
        if upload.phash is not None:
            # Robust: the post stands even if the queue can't be reached.
            transaction.on_commit(partial(_queue_duplicate_check, post.pk), robust=True)
    if cleaned_poll_options:
        PollOption.objects.bulk_create(
            [
                PollOption(post=post, text=text, order=idx)
                for idx, text in enumerate(cleaned_poll_options)
            ]
        )

    return post


def _queue_duplicate_check(post_id: int) -> None:
    from apps.media.tasks import check_duplicate_image_task  # it needs this app's models

    check_duplicate_image_task.delay(post_id)


def _hold_ai_conflict(post: Post, upload) -> None:
    """The post says "original" but its file carries AI tags: it waits for an admin.

    It stays in the feed. If the artist is right, the admin dismisses the signal, which releases
    the post.
    """
    hold_post(post, AI_CONFLICT_HOLD_REASON)
    record_signal(
        kind=IntegritySignal.Kind.PROVENANCE_CONFLICT,
        severity=IntegritySignal.Severity.MEDIUM,
        post=post,
        upload=upload,
        subject_user=post.author,
        details={"declared": post.provenance, "generator": upload.ai_metadata["generator"]},
        dedupe_key="ai_metadata",
    )


def create_post_once(author, data: PostCreateIn, idempotency_key: str = "") -> Post:
    """Create a post; replays of the same Idempotency-Key return the first post instead.

    A short cache lock makes the check-then-create atomic, so two concurrent requests with the
    same key cannot both create a post.
    """
    key = idempotency_key.strip()[:100]
    if not key:
        return create_post(author, data)

    done_key = f"posts:idem:{author.id}:{key}"
    lock_key = f"{done_key}:lock"

    def replayed() -> Post | None:
        post_id = cache.get(done_key)
        if post_id is None:
            return None
        return Post.objects.filter(pk=post_id, author=author).first()

    if (post := replayed()) is not None:
        return post
    if not cache.add(lock_key, 1, timeout=POST_IDEMPOTENCY_LOCK_TTL):
        raise HttpError(409, "A request with this Idempotency-Key is already in progress.")
    try:
        if (post := replayed()) is not None:
            return post
        post = create_post(author, data)
        cache.set(done_key, post.pk, timeout=POST_IDEMPOTENCY_TTL)
        return post
    finally:
        cache.delete(lock_key)


def _get_visible_post_or_404(user, public_id: UUID) -> Post:
    from .selectors import _visibility_q

    post = Post.objects.filter(_visibility_q(user), public_id=public_id).first()
    if post is None:
        raise HttpError(404, "Post not found.")
    return post


def toggle_soul_shard(user, public_id: UUID, ip_hash: str = "") -> dict:
    """Toggle a user's Soul Shard using Valkey write-behind (zero DB row locks on hot path).

    With Valkey, the toggle is also appended to the post's shard log with the keyed `ip_hash`
    (never the raw IP). The sync fallback skips the log.
    """
    post = _get_visible_post_or_404(user, public_id)
    r = shard_store.get_client()
    if r is None:
        with transaction.atomic():
            counts = shard_counts_for_apex(
                user_id=user.id, trust_level=user.trust_level, author_id=post.author_id
            )
            shard, created = SoulShard.objects.get_or_create(
                post=post, user=user, defaults={"counts_for_apex": counts}
            )
            if created:
                updates = {"likes_count": F("likes_count") + 1}
                if shard.counts_for_apex:
                    updates["apex_shards_count"] = F("apex_shards_count") + 1
                Post.objects.filter(pk=post.pk).update(**updates)
                sharded = True
            else:
                deleted, _ = shard.delete()
                if deleted:
                    updates = {"likes_count": Greatest(F("likes_count") - 1, 0)}
                    if shard.counts_for_apex:
                        updates["apex_shards_count"] = Greatest(F("apex_shards_count") - 1, 0)
                    Post.objects.filter(pk=post.pk).update(**updates)
                sharded = False
            post.refresh_from_db(fields=["likes_count"])
            recompute_shards_earned(post.author_id)
        return {"sharded": sharded, "likes_count": post.likes_count}

    sharded, likes_count = shard_store.toggle(
        r,
        shard_store.post_key(post.id),
        user.id,
        lambda: SoulShard.objects.filter(post=post).values_list("user_id", flat=True),
    )
    r.sadd(shard_store.DIRTY_POSTS, str(post.id))
    shard_store.log_shard_event(r, post.id, user.id, ip_hash, sharded)
    return {"sharded": sharded, "likes_count": likes_count}


def vote_poll(user, public_id: UUID, option_id: int) -> dict:
    """Atomically cast or switch a user's vote on a post's poll."""
    post = _get_visible_post_or_404(user, public_id)
    option = PollOption.objects.filter(id=option_id, post=post).first()
    if option is None:
        raise HttpError(404, "Poll option not found.")
    closes_at = poll_closes_at(post)
    if closes_at is not None and timezone.now() >= closes_at:
        raise HttpError(409, "This poll has closed.")

    with transaction.atomic():
        existing = _locked_vote(post, user)
        if existing is None:
            try:
                with transaction.atomic():  # savepoint: a concurrent first vote may win the insert
                    PollVote.objects.create(post=post, option=option, user=user)
            except IntegrityError:
                existing = _locked_vote(post, user)
            else:
                PollOption.objects.filter(pk=option.pk).update(votes_count=F("votes_count") + 1)
        if existing is not None and existing.option_id != option.id:
            PollOption.objects.filter(pk=existing.option_id, votes_count__gt=0).update(
                votes_count=F("votes_count") - 1
            )
            existing.option = option
            existing.save(update_fields=["option"])
            PollOption.objects.filter(pk=option.pk).update(votes_count=F("votes_count") + 1)

    options = list(PollOption.objects.filter(post=post).order_by("order", "id"))
    total_votes = sum(o.votes_count for o in options)
    return {"option_id": option.id, "total_votes": total_votes, "options": options}


def poll_closes_at(post: Post):
    """When voting ends on this post's poll, or None if it has no poll duration."""
    days = POLL_DURATION_DAYS.get(post.poll_duration)
    return post.created_at + timedelta(days=days) if days else None


def _locked_vote(post: Post, user) -> PollVote | None:
    return PollVote.objects.select_for_update().filter(post=post, user=user).first()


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
        raise HttpError(
            429, "Duplicate comment detected. Please wait before posting the same comment again."
        )


def _bump_post_comments_cache_version(post_id: int) -> None:
    """Increment the per-post comment cache version key so stale pages are bypassed."""
    ver_key = f"post_comments_ver:{post_id}"
    try:
        cache.incr(ver_key)
    except ValueError:
        cache.set(ver_key, 2, timeout=None)


def _notify_of_comment(post: Post, comment: PostComment, replied_to_id: int | None) -> None:
    """Tell the post's author and whoever was replied to; once if that is the same person."""
    author = comment.author
    if replied_to_id is not None:
        notify([replied_to_id], Notification.Kind.REPLY, actor=author, post=post)
    if post.author_id != replied_to_id:
        notify([post.author_id], Notification.Kind.COMMENT, actor=author, post=post)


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

    try:
        with transaction.atomic():
            if idempotency_key is not None:
                existing = PostComment.objects.filter(
                    author=user, idempotency_key=idempotency_key
                ).first()
                if existing is not None:
                    return existing

            replied_to_id = None
            if reply_to_id is not None:
                parent = (
                    # `self`, because the filter joins the author, whom a like locks after the post.
                    PostComment.objects.select_for_update(of=("self",))
                    .only("id", "post_id", "is_deleted", "author_id")
                    .filter(not_hidden_q(user, "author"), id=reply_to_id, post_id=post.id)
                    .first()
                )
                if parent is None:
                    raise HttpError(404, "Parent comment not found on this post.")
                if parent.is_deleted:
                    raise HttpError(409, "Cannot reply to a deleted comment.")
                replied_to_id = parent.author_id

            # After parent validation, so a rejected reply doesn't block a corrected retry.
            check_duplicate_comment_content(user.id, post.id, text)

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
            _notify_of_comment(post, comment, replied_to_id)
    except IntegrityError:
        if idempotency_key is not None:
            existing = PostComment.objects.filter(
                author=user, idempotency_key=idempotency_key
            ).first()
            if existing is not None:
                return existing
        raise

    _bump_post_comments_cache_version(post.id)
    return comment


def update_comment(user, comment_id: int, content: str) -> PostComment:
    """Conditionally edit an active comment owned by the user within the 15-minute window.

    The post has to be visible to them still: the answer quotes the comment they replied to.
    """
    from .selectors import _visibility_q

    text = content.strip()
    if not text or len(text) > 1000:
        raise HttpError(422, "Comment must be between 1 and 1000 characters.")

    now = timezone.now()
    cutoff = now - timedelta(minutes=15)
    own = PostComment.objects.filter(
        id=comment_id,
        author=user,
        is_deleted=False,
        post__in=Post.objects.filter(_visibility_q(user)),
    )
    updated = own.filter(created_at__gte=cutoff).update(content=text, edited_at=now)
    if updated == 0:
        if own.exists():
            raise HttpError(403, "Edit window (15 minutes) has expired.")
        raise HttpError(404, "Comment not found.")

    comment = PostComment.objects.select_related("author", "reply_to", "reply_to__author").get(
        id=comment_id
    )
    _bump_post_comments_cache_version(comment.post_id)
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
        recompute_shards_earned(comment.author_id)

    _bump_post_comments_cache_version(comment.post_id)


def toggle_comment_soul_shard(user, comment_id: int) -> dict:
    """Toggle a user's Soul Shard on a comment (Valkey write-behind, DB fallback without Redis)."""
    from .selectors import _visibility_q

    comment = (
        PostComment.objects.only("id", "post_id", "author_id", "is_deleted", "like_count")
        .filter(not_hidden_q(user, "author"), id=comment_id, is_deleted=False)
        .filter(post__in=Post.objects.filter(_visibility_q(user)))
        .first()
    )
    if comment is None:
        raise HttpError(404, "Comment not found.")

    r = shard_store.get_client()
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
            recompute_shards_earned(comment.author_id)
        _bump_post_comments_cache_version(comment.post_id)
        return {"sharded": sharded, "likes_count": likes_count}

    sharded, likes_count = shard_store.toggle(
        r,
        shard_store.comment_key(comment.id),
        user.id,
        lambda: CommentSoulShard.objects.filter(comment_id=comment.id).values_list(
            "user_id", flat=True
        ),
    )
    r.sadd(shard_store.DIRTY_COMMENTS, str(comment.id))
    _bump_post_comments_cache_version(comment.post_id)
    return {"sharded": sharded, "likes_count": likes_count}


def record_post_view(user, public_id: UUID, ip_address: str = "") -> None:
    """Record a deduplicated (24h) post view using Valkey write-behind."""
    post = _get_visible_post_or_404(user, public_id)
    if user and getattr(user, "is_authenticated", False):
        viewer_key = f"u:{user.id}"
    else:
        viewer_key = f"ip:{hash_ip(ip_address or 'anon')}"

    r = shard_store.get_client()
    if r is None:
        dedup_key = f"view:{post.id}:{viewer_key}"
        if cache.add(dedup_key, 1, timeout=86400):
            Post.objects.filter(pk=post.pk).update(views_count=F("views_count") + 1)
        return

    dedup_key = f"view:{post.id}:{viewer_key}"
    if r.set(dedup_key, "1", nx=True, ex=86400):
        r.incr(shard_store.view_delta_key(post.id))
        r.sadd(shard_store.DIRTY_VIEWS, str(post.id))


def update_post(user, public_id: UUID, data: PostUpdateIn) -> Post:
    """Edit a post's title, caption, spoiler flag, or gallery opt-in (author-only)."""
    post = Post.objects.select_related("category").filter(public_id=public_id, author=user).first()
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

    if data.include_in_gallery is not None:
        if data.include_in_gallery:
            if post.audience != Post.Audience.PUBLIC:
                raise _clan_only_not_in_gallery()
            image = (post.category, post.image_url, post.provenance)
            if post.include_in_gallery:  # already in: a banned author can still edit the post
                _validate_gallery_post(*image)
            else:
                _validate_gallery_opt_in(user, *image)
        post.include_in_gallery = data.include_in_gallery
        update_fields.append("include_in_gallery")

    if update_fields:
        update_fields.append("updated_at")
        post.save(update_fields=update_fields)
    return post


def delete_post(user, public_id: UUID) -> None:
    """Delete a post owned by the authenticated user."""
    with transaction.atomic():
        post_id = (
            Post.objects.select_for_update()
            .filter(public_id=public_id, author=user)
            .values_list("id", flat=True)
            .first()
        )
        if post_id is None:
            raise RuleViolation("not_found", "Post not found.", status=404)
        affected_authors = {user.id} | set(
            PostComment.objects.filter(post_id=post_id, is_deleted=False).values_list(
                "author_id", flat=True
            )
        )
        Post.objects.filter(pk=post_id).delete()
        for author_id in sorted(affected_authors):
            recompute_shards_earned(author_id)


def moderator_soft_delete_comments(comment_ids, *, reason: str = "") -> int:
    """Tombstone comments as a moderator, keeping Post.comments_count and caches in sync.

    Their authors are told, with the reason (a MemberReport.Reason) if there is one."""
    now = timezone.now()
    with transaction.atomic():
        targets = list(
            PostComment.objects.select_for_update()
            .filter(id__in=comment_ids, is_deleted=False)
            .values_list("id", "post_id", "author_id")
        )
        if not targets:
            return 0
        PostComment.objects.filter(id__in=[cid for cid, _, _ in targets]).update(
            is_deleted=True, deleted_at=now, content=""
        )
        per_post: dict[int, int] = {}
        affected_authors: set[int] = set()
        for comment_id, post_id, author_id in targets:
            per_post[post_id] = per_post.get(post_id, 0) + 1
            affected_authors.add(author_id)
            notify(
                [author_id],
                Notification.Kind.CONTENT_REMOVED,
                data={"about": "comment", "reason": reason},
                dedupe_key=f"removed:comment:{comment_id}",
            )
        for post_id, removed in per_post.items():
            Post.objects.filter(pk=post_id).update(
                comments_count=Greatest(F("comments_count") - removed, 0)
            )
        for author_id in sorted(affected_authors):
            recompute_shards_earned(author_id)
    for post_id in per_post:
        _bump_post_comments_cache_version(post_id)
    return len(targets)


# --- Apex eligibility switch (Post.apex_status). Holding never touches the normal feed. ---


def _apex_transition(post: Post, *, allowed_from: set[str], to: str, reason: str) -> bool:
    """Move post to `to` if its locked DB status is in allowed_from. True if it changed."""
    with transaction.atomic():
        current = Post.objects.select_for_update().only("apex_status").filter(pk=post.pk).first()
        if current is None:  # deleted meanwhile (e.g. during a bulk admin action)
            return False
        if current.apex_status not in allowed_from:
            post.apex_status = current.apex_status
            return False
        post.apex_status = to
        post.apex_status_reason = reason.strip()[:MAX_APEX_REASON]
        post.apex_status_changed_at = timezone.now()
        post.save(update_fields=["apex_status", "apex_status_reason", "apex_status_changed_at"])
    return True


def bump_gallery_cache_version() -> None:
    """Write a fresh unique Apex Gallery cache version so cached page-1 responses are bypassed."""
    cache.set(APEX_GALLERY_CACHE_VER_KEY, uuid4().hex[:12], timeout=None)


def _leave_gallery(post_id: int) -> None:
    """A held or excluded post leaves the gallery now, instead of at the next rebuild."""
    _remove_from_gallery_sets(post_id)
    try:
        # Removing a ranked post shifts every offset, so cached first pages have stale cursors.
        bump_gallery_cache_version()
    except Exception:
        logger.exception("Could not refresh the gallery cache after removing post %s", post_id)


def _remove_from_gallery_sets(post_id: int) -> None:
    """Drop a post from every gallery sorted set. rebuild_gallery_sets covers a running rebuild."""
    r = shard_store.get_client()
    if r is None:
        return
    # Every category, not just the post's own: it may have moved since the last rebuild.
    slugs = PostCategory.objects.values_list("slug", flat=True)
    keys = [gallery_zset_key(scope, lane) for scope in ("all", *slugs) for lane in GALLERY_LANES]
    try:
        pipe = r.pipeline()
        for key in keys:
            pipe.zrem(key, str(post_id))
        pipe.execute()
    except Exception:
        # Gallery reads re-check apex_status, so a missed removal only wastes a slot.
        logger.exception("Could not remove post %s from the Apex gallery sets", post_id)


def hold_post(post: Post, reason: str) -> bool:
    """eligible -> held. A no-op if the post is already held or excluded."""
    changed = _apex_transition(
        post, allowed_from={Post.ApexStatus.ELIGIBLE}, to=Post.ApexStatus.HELD, reason=reason
    )
    if changed:
        transaction.on_commit(partial(_leave_gallery, post.pk))
    return changed


def release_post(post: Post) -> bool:
    """held -> eligible only; never un-excludes a post."""
    return _apex_transition(
        post, allowed_from={Post.ApexStatus.HELD}, to=Post.ApexStatus.ELIGIBLE, reason=""
    )


@transaction.atomic
def exclude_post(post: Post, reason: str) -> bool:
    """Any status -> excluded. The post also loses its Verified OC badge."""
    changed = _apex_transition(
        post,
        allowed_from={Post.ApexStatus.ELIGIBLE, Post.ApexStatus.HELD},
        to=Post.ApexStatus.EXCLUDED,
        reason=reason,
    )
    if changed:
        Post.objects.filter(pk=post.pk).update(is_verified_oc=False)
        post.is_verified_oc = False
        transaction.on_commit(partial(_leave_gallery, post.pk))
    return changed
