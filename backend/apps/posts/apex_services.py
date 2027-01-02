import logging
from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime, timedelta
from functools import partial
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, connection, transaction
from django.db.models import Count, F, Q, QuerySet
from django.utils import timezone

from apps.clans.models import Clan
from apps.users.selectors import profile_cache_key
from common.errors import RuleViolation

from . import shard_store
from .apex_keys import (
    APEX_HOF_CACHE_VER_KEY,
    GalleryLane,
    gallery_built_key,
    gallery_lock_key,
    gallery_zset_key,
    hof_entries_key,
    hof_periods_key,
)
from .apex_status import apex_allowed_q, is_apex_banned, not_banned_q, provenance_apex_q
from .models import ApexSpotlight, HallOfFameEntry, Post, PostCategory, PostComment, SoulShard
from .periods import PeriodType, latest_closed_period_key, period_bounds, period_key_for
from .selectors import _serialize_author

logger = logging.getLogger(__name__)

GALLERY_ZADD_CHUNK_SIZE = 1000
GALLERY_REBUILD_LOCK_TTL = 240  # seconds; shorter than the 300s trending cadence
SPOTLIGHT_CACHE_TTL = 300  # seconds
APEX_SPOTLIGHT_CACHE_VER_KEY = "apex:spotlight:ver"
_RELEASE_LOCK_LUA = (
    "if redis.call('get', KEYS[1]) == ARGV[1] then "
    "return redis.call('del', KEYS[1]) else return 0 end"
)


# One Hall of Fame candidate: (post, score, S_period, C_period).
RankedPost = tuple[Post, float, int, int]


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
            f"{prefix}deletion_requested_at": None,
        }
    ) & not_banned_q(now, prefix)


def is_author_apex_eligible(user, now: datetime | None = None) -> bool:
    """Check all Apex author gates in Python on an already-loaded user (no DB query)."""
    now = now or timezone.now()
    cutoff = now - timedelta(days=settings.APEX_MIN_ACCOUNT_AGE_DAYS)
    return (
        not user.is_private
        and user.is_active
        and user.deletion_requested_at is None
        and user.date_joined <= cutoff
        and user.shards_earned >= settings.APEX_MIN_SHARDS_EARNED
        and not is_apex_banned(user, now)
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
        "is_spoiler": post.is_spoiler,
        "category_slug": category.slug,
        "category_name": category.name,
        "author_username": author["username"],
        "author_display_name": author["display_name"],
        "author_avatar_url": author["avatar_url"],
    }


def period_engagement(period_type: PeriodType, period_key: str) -> dict[int, tuple[int, int]]:
    """Return {post_id: (S_period, C_period)} for engagement inside [start, end).

    S_period counts shards with counts_for_apex=True, C_period non-author comments.
    """
    start, end = period_bounds(period_type, period_key)

    shard_rows = (
        SoulShard.objects.filter(counts_for_apex=True, created_at__gte=start, created_at__lt=end)
        .values("post_id")
        .annotate(shards=Count("user_id", distinct=True))
    )
    comment_rows = (
        PostComment.objects.filter(created_at__gte=start, created_at__lt=end, is_deleted=False)
        .exclude(author_id=F("post__author_id"))
        .values("post_id")
        .annotate(comments=Count("id"))
    )

    engagement: dict[int, tuple[int, int]] = {
        row["post_id"]: (row["shards"], 0) for row in shard_rows
    }
    for row in comment_rows:
        post_id = row["post_id"]
        shards = engagement[post_id][0] if post_id in engagement else 0
        engagement[post_id] = (shards, row["comments"])
    return engagement


def engagement_for_post(post: Post, period_type: PeriodType, period_key: str) -> tuple[int, int]:
    """Return (S_period, C_period) for a single post inside [start, end)."""
    start, end = period_bounds(period_type, period_key)
    shards = (
        SoulShard.objects.filter(
            post_id=post.pk, counts_for_apex=True, created_at__gte=start, created_at__lt=end
        )
        .values("user_id")
        .distinct()
        .count()
    )
    comments = (
        PostComment.objects.filter(
            post_id=post.pk, created_at__gte=start, created_at__lt=end, is_deleted=False
        )
        .exclude(author_id=post.author_id)
        .count()
    )
    return shards, comments


def rank_hall_of_fame(
    period_type: PeriodType, period_key: str, now: datetime | None = None, *, top_only: bool = True
) -> dict[str, list[RankedPost]]:
    """Rank Hall of Fame candidates for 'all' and each active, gallery-eligible category.

    Stops at the top APEX_HOF_TOP_N unless top_only is False, which callers need when some of
    those can't be placed.
    """
    now = now or timezone.now()
    engagement = period_engagement(period_type, period_key)
    gallery_slugs = list(
        PostCategory.objects.filter(is_active=True, is_gallery_eligible=True).values_list(
            "slug", flat=True
        )
    )
    scopes = ["all", *gallery_slugs]

    min_sharders = settings.APEX_HOF_MIN_UNIQUE_SHARDERS
    qualifying_ids = [
        post_id for post_id, (shards, _) in engagement.items() if shards >= min_sharders
    ]
    if not qualifying_ids:
        return {scope: [] for scope in scopes}

    posts = list(
        Post.objects.filter(
            id__in=qualifying_ids, category__is_active=True, audience=Post.Audience.PUBLIC
        )
        .filter(eligible_author_q(now))
        .filter(apex_allowed_q(), provenance_apex_q())
        .select_related("author", "category")
    )

    scored: list[RankedPost] = []
    for post in posts:
        shards, comments = engagement[post.id]
        score = float(3 * shards + 2 * comments)
        scored.append((post, score, shards, comments))

    # Higher score, higher S_period, earlier post.created_at, lower post.id.
    scored.sort(key=lambda item: (-item[1], -item[2], item[0].created_at, item[0].id))

    top_n = settings.APEX_HOF_TOP_N if top_only else None
    ranked: dict[str, list[RankedPost]] = {"all": scored[:top_n]}
    for slug in gallery_slugs:
        ranked[slug] = [item for item in scored if item[0].category.slug == slug][:top_n]
    return ranked


def invalidate_hof_cache(
    period_type: PeriodType,
    period_key: str,
    scopes: Iterable[str],
    author_ids: Iterable[int | None],
) -> None:
    """Clear Hall of Fame caches for the period/scopes and affected authors' profile caches."""
    keys: list[str] = []
    for scope in dict.fromkeys(scopes):
        keys.append(hof_entries_key(period_type, period_key, scope))
        keys.append(hof_periods_key(period_type, scope))

    clean_author_ids = {uid for uid in author_ids if uid is not None}
    if clean_author_ids:
        User = get_user_model()
        usernames = User.objects.filter(id__in=clean_author_ids).values_list("username", flat=True)
        keys.extend(profile_cache_key(username) for username in usernames)

    if not keys:
        return

    try:
        # The new version comes first: a reader that loaded rows before this write can then no
        # longer store them as current, even if it does so after the delete.
        _expire_hof_cache()
        cache.delete_many(keys)
    except Exception:
        logger.exception(
            "Failed to invalidate Hall of Fame cache for %s %s", period_type, period_key
        )


def keep_spoiler_of_deleted_post(sender, instance: Post, **kwargs) -> None:
    """Hall of Fame entries outlive their post, so they take over its final spoiler flag.

    While the post exists its own flag is used, so edits don't need to touch the entries. A signal,
    because posts are also deleted in the admin and along with their author.
    """
    outdated = [
        entry
        for entry in HallOfFameEntry.objects.select_for_update().filter(post_id=instance.pk)
        if entry.snapshot.get("is_spoiler") is not instance.is_spoiler
    ]
    for entry in outdated:
        entry.snapshot["is_spoiler"] = instance.is_spoiler
        transaction.on_commit(
            partial(invalidate_hof_cache, entry.period_type, entry.period_key, [entry.scope], [])
        )
    HallOfFameEntry.objects.bulk_update(outdated, ["snapshot"])


def acquire_hof_scope_lock(period_type: str, period_key: str, scope: str) -> None:
    """Serialize concurrent Hall of Fame writes for (period_type, period_key, scope) on Postgres."""
    if connection.vendor != "postgresql":
        return
    lock_key = f"apex:hof:{period_type}:{period_key}:{scope}"
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [lock_key])


# Why the review revoked an entry over its author, not its post. Both can be undone, so these
# don't keep the post out for good. Admin reasons always start with "admin".
AUTHOR_BANNED = "system: author banned from The Apex"
AUTHOR_INACTIVE = "system: author's account is deactivated"


def blocked_post_ids(entries: Iterable[HallOfFameEntry]) -> set[int | None]:
    """Posts that can't be placed in this scope: already there, or revoked for good."""
    return {
        entry.post_id
        for entry in entries
        if entry.status != HallOfFameEntry.Status.REVOKED
        or entry.revoked_reason not in (AUTHOR_BANNED, AUTHOR_INACTIVE)
    }


def is_unfinished(entry: HallOfFameEntry, period_end: datetime) -> bool:
    """Computed before its period closed (allow_open), so its score and rank aren't final."""
    return entry.status == HallOfFameEntry.Status.PROVISIONAL and entry.awarded_at < period_end


def last_settled_rank(entries: Iterable[HallOfFameEntry]) -> int:
    """The lowest published rank of a scope (0 if none). Nothing at or above it moves any more.

    Manual rows don't settle anything: they are pinned to their own rank and stepped over.
    """
    published = HallOfFameEntry.Status.PUBLISHED
    return max((e.rank for e in entries if e.status == published and not e.is_manual), default=0)


def credit_clan(entry: HallOfFameEntry) -> None:
    """Credit the clan that the author is in now, which needn't be the one they posted to."""
    clan = Clan.objects.filter(memberships__user=entry.author_id).first()
    entry.clan = clan
    entry.clan_name = clan.name if clan else ""
    entry.clan_tag = clan.tag if clan else ""


def rename_credited_clan(clan: Clan) -> None:
    """Take a name that an admin reset out of the Hall of Fame too, where it would return once the
    clan disbands."""
    if HallOfFameEntry.objects.filter(clan=clan).update(clan_name=clan.name):
        transaction.on_commit(_expire_hof_cache, robust=True)


def _expire_hof_cache() -> None:
    cache.set(APEX_HOF_CACHE_VER_KEY, uuid4().hex[:12], timeout=None)


def provisional_entry(
    period_type: str, period_key: str, scope: str, rank: int, candidate: RankedPost
) -> HallOfFameEntry:
    """An unsaved computed entry, which admins can review before it goes public."""
    post, score, shards, comments = candidate
    entry = HallOfFameEntry(
        period_type=period_type,
        period_key=period_key,
        scope=scope,
        rank=rank,
        post=post,
        author=post.author,
        score=score,
        shards=shards,
        comments=comments,
        snapshot=build_hof_snapshot(post),
        status=HallOfFameEntry.Status.PROVISIONAL,
    )
    credit_clan(entry)
    return entry


def compute_hall_of_fame_by_scope(
    period_type: PeriodType,
    period_key: str,
    *,
    force: bool = False,
    allow_open: bool = False,
    now: datetime | None = None,
) -> dict[str, int]:
    """Snapshot provisional Hall of Fame winners per scope and return {scope: rows_written}.

    A scope that already has entries is skipped, unless its period has closed since they were
    computed: then they are rebuilt, as with force. With force, its provisional entries below the
    last published rank are rebuilt; published and manual entries stay, and revoked posts never
    come back.
    """
    now = now or timezone.now()
    _, end = period_bounds(period_type, period_key)
    if end > now and not allow_open:
        raise ValueError(
            f"Period {period_type} {period_key} has not closed yet (ends at {end.isoformat()})."
        )

    ranked = rank_hall_of_fame(period_type, period_key, now=now, top_only=False)
    top_n = settings.APEX_HOF_TOP_N
    counts: dict[str, int] = {}

    for scope, candidates in ranked.items():
        with transaction.atomic():
            acquire_hof_scope_lock(period_type, period_key, scope)
            existing = list(
                HallOfFameEntry.objects.select_for_update().filter(
                    period_type=period_type,
                    period_key=period_key,
                    scope=scope,
                )
            )
            unfinished = end <= now and any(is_unfinished(entry, end) for entry in existing)
            if existing and not force and not unfinished:
                counts[scope] = 0
                continue

            affected_author_ids: set[int] = set()
            settled = last_settled_rank(existing)
            rebuilt = [
                entry
                for entry in existing
                if entry.status == HallOfFameEntry.Status.PROVISIONAL and entry.rank > settled
            ]
            affected_author_ids.update(e.author_id for e in rebuilt if e.author_id is not None)
            deleted_count, _ = HallOfFameEntry.objects.filter(
                pk__in=[entry.pk for entry in rebuilt]
            ).delete()

            kept = [entry for entry in existing if entry not in rebuilt]
            blocked = blocked_post_ids(kept)
            taken_ranks = {
                entry.rank for entry in kept if entry.status != HallOfFameEntry.Status.REVOKED
            }
            free_ranks = [r for r in range(settled + 1, top_n + 1) if r not in taken_ranks]
            free_candidates = [c for c in candidates if c[0].id not in blocked]

            to_create: list[HallOfFameEntry] = []
            for rank, candidate in zip(free_ranks, free_candidates, strict=False):
                to_create.append(provisional_entry(period_type, period_key, scope, rank, candidate))
                affected_author_ids.add(candidate[0].author_id)

            if to_create:
                try:
                    with transaction.atomic():
                        HallOfFameEntry.objects.bulk_create(to_create)
                except IntegrityError:
                    if force:
                        raise
                    counts[scope] = 0
                    continue

            counts[scope] = len(to_create)
            if to_create or deleted_count:
                transaction.on_commit(
                    partial(
                        invalidate_hof_cache,
                        period_type,
                        period_key,
                        [scope],
                        list(affected_author_ids),
                    )
                )

    return counts


def compute_hall_of_fame(
    period_type: PeriodType,
    period_key: str,
    *,
    force: bool = False,
    allow_open: bool = False,
    now: datetime | None = None,
) -> int:
    """Snapshot Hall of Fame winners for all scopes and return total entries written."""
    return sum(
        compute_hall_of_fame_by_scope(
            period_type,
            period_key,
            force=force,
            allow_open=allow_open,
            now=now,
        ).values()
    )


def compute_latest_closed_hall_of_fame(
    period_type: PeriodType, *, now: datetime | None = None
) -> tuple[str, int]:
    """Compute the latest closed period for `period_type` and return (period_key, written)."""
    now = now or timezone.now()
    period_key = latest_closed_period_key(period_type, now)
    written = compute_hall_of_fame(period_type, period_key, now=now)
    return period_key, written


def save_manual_hof_entry(entry: HallOfFameEntry, *, curated_by) -> HallOfFameEntry:
    """Persist a manually curated HallOfFameEntry with snapshot, engagement, and cache clear.

    It is published at once: the admin who picked it has already reviewed it.
    """
    with transaction.atomic():
        acquire_hof_scope_lock(entry.period_type, entry.period_key, entry.scope)
        previous = None
        if entry.pk:
            previous = (
                HallOfFameEntry.objects.select_for_update()
                .exclude(status=HallOfFameEntry.Status.REVOKED)
                .filter(pk=entry.pk)
                .values_list("period_type", "period_key", "scope", "author_id")
                .first()
            )
            if previous is None:
                raise RuleViolation(
                    "entry_revoked", "This entry was revoked or deleted. Add a new one.", 409
                )

        post = Post.objects.select_related("author", "category").get(pk=entry.post_id)
        if post.audience != Post.Audience.PUBLIC:
            raise RuleViolation(
                "post_not_public", "Members-only posts can't enter the Hall of Fame."
            )
        shards, comments = engagement_for_post(post, entry.period_type, entry.period_key)
        entry.is_manual = True
        entry.curated_by = curated_by
        entry.author = post.author
        credit_clan(entry)
        entry.snapshot = build_hof_snapshot(post)
        entry.shards = shards
        entry.comments = comments
        entry.score = float(3 * shards + 2 * comments)
        entry.status = HallOfFameEntry.Status.PUBLISHED
        entry.published_at = entry.published_at or timezone.now()
        entry.save()

        transaction.on_commit(
            partial(
                invalidate_hof_cache,
                entry.period_type,
                entry.period_key,
                [entry.scope],
                [entry.author_id],
            )
        )
        if previous is not None:
            old_type, old_key, old_scope, old_author_id = previous
            if (old_type, old_key, old_scope, old_author_id) != (
                entry.period_type,
                entry.period_key,
                entry.scope,
                entry.author_id,
            ):
                transaction.on_commit(
                    partial(
                        invalidate_hof_cache,
                        old_type,
                        old_key,
                        [old_scope],
                        [old_author_id],
                    )
                )

    return entry


def delete_hof_entry(entry: HallOfFameEntry) -> None:
    """Delete a single HallOfFameEntry and invalidate affected caches after commit."""
    with transaction.atomic():
        period_type = entry.period_type
        period_key = entry.period_key
        scope = entry.scope
        author_id = entry.author_id
        entry.delete()
        transaction.on_commit(
            partial(invalidate_hof_cache, period_type, period_key, [scope], [author_id])
        )


def delete_hof_entries(queryset) -> int:
    """Bulk-delete HallOfFameEntry rows and invalidate all affected caches after commit."""
    with transaction.atomic():
        affected: dict[tuple[str, str], tuple[set[str], set[int]]] = defaultdict(
            lambda: (set(), set())
        )
        for period_type, period_key, scope, author_id in queryset.values_list(
            "period_type", "period_key", "scope", "author_id"
        ):
            scopes, author_ids = affected[(period_type, period_key)]
            scopes.add(scope)
            if author_id is not None:
                author_ids.add(author_id)

        deleted, _ = queryset.delete()

        for (period_type, period_key), (scopes, author_ids) in affected.items():
            transaction.on_commit(
                partial(
                    invalidate_hof_cache,
                    period_type,
                    period_key,
                    list(scopes),
                    list(author_ids),
                )
            )

    return deleted


def _release_gallery_lock(client, lock_key: str, token: str) -> None:
    try:
        client.eval(_RELEASE_LOCK_LUA, 1, lock_key, token)
    except Exception:
        logger.exception("Failed to release Apex gallery rebuild lock %s", lock_key)


def _validate_gallery_lane(lane: str) -> GalleryLane:
    if lane == "trending":
        return "trending"
    if lane == "top":
        return "top"
    raise ValueError(f"Unknown gallery lane: {lane!r}. Expected 'trending' or 'top'.")


def score_trending(
    shards: int, comments: int, views: int, created_at: datetime, now: datetime
) -> float:
    """Compute the Apex Art Gallery trending score for a post."""
    age_hours = max(0.0, (now - created_at).total_seconds() / 3600.0)
    capped_views = min(views, 50 * shards + 500)
    return (3 * shards + 2 * comments + 0.1 * capped_views) / ((age_hours + 2.0) ** 1.5)


def score_top(shards: int, comments: int) -> float:
    """Compute the Apex Art Gallery top (all-time) score for a post."""
    return float(shards * 1_000_000 + 2 * comments)


def gallery_candidates(
    lane: GalleryLane,
    now: datetime | None = None,
    category_slug: str | None = None,
) -> QuerySet[Post]:
    """Return gallery-eligible posts annotated with non-self, non-deleted comment counts."""
    valid_lane = _validate_gallery_lane(lane)
    now = now or timezone.now()

    qs = (
        Post.objects.filter(
            include_in_gallery=True,
            category__is_gallery_eligible=True,
            category__is_active=True,
        )
        .exclude(image_url="")
        .filter(eligible_author_q(now))
        .filter(apex_allowed_q(), provenance_apex_q())
    )
    if valid_lane == "trending":
        cutoff = now - timedelta(days=settings.APEX_TRENDING_WINDOW_DAYS)
        qs = qs.filter(created_at__gte=cutoff)
    if category_slug is not None:
        qs = qs.filter(category__slug=category_slug)

    return (
        qs.select_related("category")
        .only("id", "apex_shards_count", "views_count", "created_at", "category__slug")
        .annotate(
            apex_comments=Count(
                "comments",
                filter=Q(comments__is_deleted=False) & ~Q(comments__author_id=F("author_id")),
                distinct=True,
            )
        )
    )


def _drop_posts_held_during_rebuild(
    client, lane: GalleryLane, by_scope: dict[str, dict[str, float]]
) -> None:
    """Remove posts held or excluded after the rebuild read its candidates.

    The rename may have put them back. Checking after publishing leaves no gap: a hold that
    commits before this query is seen here, and a later one removes the post itself.
    """
    opted_in = Post.objects.filter(include_in_gallery=True).exclude(apex_allowed_q())
    stale = [str(pk) for pk in opted_in.values_list("id", flat=True) if str(pk) in by_scope["all"]]
    if not stale:
        return
    pipe = client.pipeline()
    for scope in by_scope:
        pipe.zrem(gallery_zset_key(scope, lane), *stale)
    pipe.execute()


def rebuild_gallery_sets(lane: GalleryLane, now: datetime | None = None) -> int:
    """Atomically rebuild Valkey gallery sorted sets for `lane`. Returns scored post count."""
    valid_lane = _validate_gallery_lane(lane)
    client = shard_store.get_client()
    if client is None:
        return 0

    lock_key = gallery_lock_key(valid_lane)
    lock_token = uuid4().hex
    try:
        acquired = client.set(lock_key, lock_token, nx=True, ex=GALLERY_REBUILD_LOCK_TTL)
    except Exception:
        logger.exception("Failed to acquire Apex gallery rebuild lock for lane %s", valid_lane)
        return 0
    if not acquired:
        logger.info("Skipping overlapping Apex gallery rebuild for lane %s", valid_lane)
        return 0

    try:
        now = now or timezone.now()
        eligible_slugs = list(
            PostCategory.objects.filter(is_active=True, is_gallery_eligible=True).values_list(
                "slug", flat=True
            )
        )
        by_scope: dict[str, dict[str, float]] = {"all": {}}
        for slug in eligible_slugs:
            by_scope[slug] = {}

        scored_count = 0
        for post in gallery_candidates(valid_lane, now=now):
            if valid_lane == "trending":
                score = score_trending(
                    post.apex_shards_count,
                    post.apex_comments,
                    post.views_count,
                    post.created_at,
                    now,
                )
            else:
                score = score_top(post.apex_shards_count, post.apex_comments)
            member = str(post.id)
            by_scope["all"][member] = score
            by_scope.setdefault(post.category.slug, {})[member] = score
            scored_count += 1

        try:
            pipe = client.pipeline()
            for scope, mapping in by_scope.items():
                key = gallery_zset_key(scope, valid_lane)
                tmp_key = f"{key}:tmp"
                if mapping:
                    pipe.delete(tmp_key)
                    items = list(mapping.items())
                    for i in range(0, len(items), GALLERY_ZADD_CHUNK_SIZE):
                        pipe.zadd(tmp_key, dict(items[i : i + GALLERY_ZADD_CHUNK_SIZE]))
                    pipe.rename(tmp_key, key)
                else:
                    pipe.delete(tmp_key, key)
            pipe.set(gallery_built_key(valid_lane), now.isoformat())
            pipe.execute()
            _drop_posts_held_during_rebuild(client, valid_lane, by_scope)
        except Exception:
            logger.exception("Failed to rebuild Apex gallery sorted sets for lane %s", valid_lane)
            return 0

        return scored_count
    finally:
        _release_gallery_lock(client, lock_key, lock_token)


def spotlight_cache_key(week_key: str, ver: str | int = 1) -> str:
    return f"apex:spotlight:{week_key}:v{ver}"


def invalidate_spotlight_cache(week_keys: Iterable[str] = ()) -> None:
    """Advance the spotlight cache generation so in-flight readers cannot restore stale values."""
    _ = week_keys
    try:
        cache.set(APEX_SPOTLIGHT_CACHE_VER_KEY, uuid4().hex[:12], timeout=None)
    except Exception:
        logger.exception("Failed to advance Apex spotlight cache version")


def pick_apex_spotlight(now: datetime | None = None) -> ApexSpotlight | None:
    """Pick the Category of the Week for `now`'s ISO week if none exists yet."""
    now = now or timezone.now()
    week_key = period_key_for("weekly", now)
    existing = ApexSpotlight.objects.select_related("category").filter(week_key=week_key).first()
    if existing is not None:
        return existing

    window_start = now - timedelta(days=7)
    winner = (
        PostCategory.objects.filter(is_active=True, is_gallery_eligible=True)
        .annotate(
            recent_gallery_posts=Count(
                "posts",
                filter=Q(
                    posts__include_in_gallery=True,
                    posts__created_at__gte=window_start,
                    posts__created_at__lt=now,
                )
                & ~Q(posts__image_url=""),
                distinct=True,
            )
        )
        .filter(recent_gallery_posts__gt=0)
        .order_by("-recent_gallery_posts", "order", "name")
        .first()
    )
    if winner is None:
        return None

    try:
        spotlight, created = ApexSpotlight.objects.get_or_create(
            week_key=week_key,
            defaults={"category": winner, "headline": "", "is_auto": True},
        )
    except IntegrityError:
        return ApexSpotlight.objects.select_related("category").get(week_key=week_key)

    if created:
        transaction.on_commit(partial(invalidate_spotlight_cache, [week_key]))
    return spotlight
