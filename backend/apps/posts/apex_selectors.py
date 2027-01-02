import base64
import binascii
import logging
from collections.abc import Callable
from datetime import datetime
from functools import partial

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Count, Q
from django.utils import timezone

from apps.clans.models import Clan
from apps.clans.selectors import clan_mini
from apps.users.visibility import not_hidden_q
from common.errors import RuleViolation

from . import shard_store
from .apex_champions import (
    champion_summaries_for_posts as champion_summaries_for_posts,
)
from .apex_champions import (
    champion_summaries_for_users as champion_summaries_for_users,
)
from .apex_keys import (
    APEX_GALLERY_CACHE_VER_KEY,
    APEX_HOF_CACHE_VER_KEY,
    hof_entries_key,
    hof_periods_key,
)
from .apex_services import (
    APEX_SPOTLIGHT_CACHE_VER_KEY,
    SPOTLIGHT_CACHE_TTL,
    GalleryLane,
    gallery_built_key,
    gallery_candidates,
    gallery_zset_key,
    score_top,
    score_trending,
    spotlight_cache_key,
)
from .apex_status import apex_allowed_q, not_banned_q, provenance_apex_q
from .models import ApexSpotlight, HallOfFameEntry, Post, PostCategory
from .periods import (
    PeriodType,
    is_valid_period_key,
    latest_closed_period_key,
    period_bounds,
    period_key_for,
)
from .selectors import (
    _overlay_live_post_shards,
    _overlay_live_post_shards_by_id,
    _serialize_feed_post,
    _viewer_state,
    annotated_viewer_state,
    leave_out_hidden_comments,
    list_active_categories,
    with_viewer_state,
)

logger = logging.getLogger(__name__)

FALLBACK_CANDIDATE_CAP = 500
FALLBACK_REBUILD_LOCK_TTL = 60  # seconds
_SPOTLIGHT_NONE_SENTINEL = "__none__"
MAX_HOF_PERIODS = 52
MAX_EMPTY_PAGES = 5  # skipped in one request
PRIVATE_CREATOR = {
    "author_username": "",
    "author_display_name": "Private creator",
    "author_avatar_url": "",
}


def _cache_get(key: str, default=None):
    """Read from Django's cache, treating Valkey/cache outages as cache misses."""
    try:
        return cache.get(key, default)
    except Exception:
        logger.exception("Cache read failed for %s; falling back to Postgres", key)
        return default


def _cache_set(key: str, value, timeout: int | None) -> None:
    """Write to Django's cache without failing the request on Valkey/cache outages."""
    try:
        cache.set(key, value, timeout)
    except Exception:
        logger.exception("Cache write failed for %s", key)


def _cache_add(key: str, value, timeout: int) -> bool:
    """Acquire a short cache lock, returning False if the cache backend is unreachable."""
    try:
        return bool(cache.add(key, value, timeout))
    except Exception:
        logger.exception("Cache lock add failed for %s", key)
        return False


def _live_gallery_post_q() -> Q:
    """What must hold right now for the gallery to show a post, however old the ranking is."""
    return (
        Q(
            author__is_private=False,
            author__is_active=True,
            author__deletion_requested_at__isnull=True,
            include_in_gallery=True,
            category__is_active=True,
            category__is_gallery_eligible=True,
        )
        & ~Q(image_url="")
        & not_banned_q()
        & apex_allowed_q()
        & provenance_apex_q()
    )


def encode_gallery_cursor(offset: int) -> str:
    """Encode a non-negative offset into an opaque urlsafe-base64 gallery cursor."""
    return base64.urlsafe_b64encode(f"o:{offset}".encode("ascii")).decode("ascii")


def decode_gallery_cursor(cursor: str | None) -> int:
    """Decode an opaque gallery cursor (`o:<offset>`) or raise 400."""
    if cursor is None:
        return 0
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("ascii")
        prefix, offset_str = raw.split(":", 1)
        if prefix != "o" or not offset_str.isdigit():
            raise ValueError("bad cursor format")
        offset = int(offset_str)
    except (ValueError, UnicodeError, binascii.Error) as exc:
        raise RuleViolation("invalid_cursor", "Invalid cursor.", 400) from exc
    return offset


def _serialize_category(category: PostCategory) -> dict:
    return {
        "id": category.id,
        "name": category.name,
        "slug": category.slug,
        "is_gallery_eligible": category.is_gallery_eligible,
    }


def _serialize_gallery_post(post: Post, *, champion_map: dict[int, dict] | None = None) -> dict:
    """Serialize a post without viewer state using plain cache-safe dicts."""
    data = _serialize_feed_post(
        post,
        sharded_ids=set(),
        bookmarked_ids=set(),
        vote_map={},
        champion_map=champion_map,
    )
    data["category"] = _serialize_category(post.category)
    data["poll_options"] = [
        {
            "id": opt.id,
            "text": opt.text,
            "votes_count": opt.votes_count,
            "order": opt.order,
        }
        for opt in post.poll_options.all()
    ]
    return data


def _validate_gallery_category(category: str) -> str:
    if category == "all":
        return "all"
    for cat in list_active_categories():
        if cat.slug == category and cat.is_gallery_eligible:
            return category
    raise RuleViolation("unknown_gallery_category", "Unknown gallery category.", 404)


def _enqueue_gallery_rebuild(lane: GalleryLane) -> None:
    """Trigger a background gallery rebuild at most once per 60s when the cache is cold."""
    lock_key = f"apex:gallery:rebuild_lock:{lane}"
    if not _cache_add(lock_key, 1, FALLBACK_REBUILD_LOCK_TTL):
        return
    try:
        from .tasks import refresh_apex_gallery_scores_task

        refresh_apex_gallery_scores_task.delay(lane)
    except Exception:
        logger.exception("Failed to enqueue Apex gallery rebuild for lane %s", lane)


def _get_gallery_page_ids(
    category: str,
    lane: GalleryLane,
    offset: int,
    limit: int,
    now: datetime,
) -> tuple[list[int], bool]:
    """Return `(page_ids, has_more)` from Valkey ZSETs or the Postgres fallback."""
    client = None
    try:
        client = shard_store.get_client()
    except Exception:
        logger.exception("Failed to acquire Valkey client for Apex gallery; falling back to DB")

    if client is not None:
        try:
            if client.exists(gallery_built_key(lane)):
                raw = client.zrevrange(gallery_zset_key(category, lane), offset, offset + limit)
                ids = [int(member) for member in raw]
                return ids[:limit], len(ids) > limit
            _enqueue_gallery_rebuild(lane)
        except Exception:
            logger.exception(
                "Valkey gallery read failed for %s:%s; falling back to Postgres",
                category,
                lane,
            )

    qs = gallery_candidates(lane, now=now, category_slug=None if category == "all" else category)
    order_field = "-created_at" if lane == "trending" else "-apex_shards_count"
    candidates = list(qs.order_by(order_field)[:FALLBACK_CANDIDATE_CAP])

    scored: list[tuple[int, float]] = []
    for post in candidates:
        if lane == "trending":
            score = score_trending(
                post.apex_shards_count,
                post.apex_comments,
                post.views_count,
                post.created_at,
                now,
            )
        else:
            score = score_top(post.apex_shards_count, post.apex_comments)
        scored.append((post.id, score))

    # Match Redis ZREVRANGE tie-breaking: higher score, then member string descending.
    scored.sort(key=lambda pair: (pair[1], str(pair[0]).encode()), reverse=True)
    window = [post_id for post_id, _ in scored[offset : offset + limit + 1]]
    return window[:limit], len(window) > limit


def _load_gallery_page(
    category: str,
    lane: GalleryLane,
    offset: int,
    limit: int,
    now: datetime,
) -> dict:
    """Load one viewer-independent page of gallery posts, preserving ranked order."""
    page_ids, has_more = _get_gallery_page_ids(category, lane, offset, limit, now)
    ordered_posts: list[Post] = []
    if page_ids:
        posts = (
            Post.objects.filter(id__in=page_ids)
            .filter(_live_gallery_post_q())
            .select_related("author", "category", "clan")
            .prefetch_related("poll_options")
        )
        by_id = {post.id: post for post in posts}
        ordered_posts = [by_id[pid] for pid in page_ids if pid in by_id]

    champion_map = champion_summaries_for_posts([post.id for post in ordered_posts])
    next_cursor = encode_gallery_cursor(offset + limit) if has_more else None
    return {
        "post_ids": [post.id for post in ordered_posts],
        "items": [
            _serialize_gallery_post(post, champion_map=champion_map) for post in ordered_posts
        ],
        "next_cursor": next_cursor,
    }


def _filter_page(page: dict, viewer=None) -> dict:
    """Drop posts from a shared page that are now deleted, private, opted out, or held, and those
    of people hidden from the viewer."""
    post_ids: list[int] = page["post_ids"]
    if not post_ids:
        return page

    live = Post.objects.filter(id__in=post_ids).filter(
        _live_gallery_post_q(), not_hidden_q(viewer, "author")
    )
    # What the viewer did with the posts comes along, to save another query for it.
    live_posts = list(with_viewer_state(live, viewer).only("id"))
    live_ids = {post.id for post in live_posts}
    viewer_state = annotated_viewer_state(live_posts)
    if len(live_ids) == len(post_ids):
        return {**page, "viewer_state": viewer_state}

    filtered_ids: list[int] = []
    filtered_items: list[dict] = []
    for post_id, item in zip(post_ids, page["items"], strict=True):
        if post_id in live_ids:
            filtered_ids.append(post_id)
            filtered_items.append(item)
    return {
        "post_ids": filtered_ids,
        "items": filtered_items,
        "next_cursor": page["next_cursor"],
        "viewer_state": viewer_state,
    }


def _overlay_gallery_viewer_state(page: dict, viewer) -> list[dict]:
    """Copy cached gallery items and overlay viewer-specific flags and live shard state."""
    post_ids: list[int] = page["post_ids"]
    items = [dict(item) for item in page["items"]]
    if not items:
        return items

    sharded_ids, bookmarked_ids, vote_map, hidden_comments = page.get(
        "viewer_state"
    ) or _viewer_state(viewer, post_ids)
    for post_id, item in zip(post_ids, items, strict=True):
        item["is_sharded"] = post_id in sharded_ids
        item["is_bookmarked"] = post_id in bookmarked_ids
        item["user_vote_option_id"] = vote_map.get(post_id)

    _overlay_live_post_shards_by_id(items, post_ids, viewer)
    leave_out_hidden_comments(items, post_ids, hidden_comments)
    return items


def get_current_spotlight(now: datetime | None = None) -> dict | None:
    """Return the active Category of the Week for `now`'s ISO week, cached for 300s."""
    now = now or timezone.now()
    week_key = period_key_for("weekly", now)
    ver = _cache_get(APEX_SPOTLIGHT_CACHE_VER_KEY, 1)
    key = spotlight_cache_key(week_key, ver)

    cached = _cache_get(key)
    if cached == _SPOTLIGHT_NONE_SENTINEL:
        return None
    if cached is not None:
        return dict(cached)

    row = ApexSpotlight.objects.select_related("category").filter(week_key=week_key).first()
    if row is None or not row.category.is_active or not row.category.is_gallery_eligible:
        _cache_set(key, _SPOTLIGHT_NONE_SENTINEL, SPOTLIGHT_CACHE_TTL)
        return None

    data = {
        "week_key": row.week_key,
        "category": _serialize_category(row.category),
        "headline": row.headline,
    }
    _cache_set(key, data, SPOTLIGHT_CACHE_TTL)
    return dict(data)


def list_gallery(
    *,
    viewer,
    category: str = "all",
    lane: GalleryLane = "trending",
    cursor: str | None = None,
    limit: int = 20,
    now: datetime | None = None,
) -> dict:
    """Return paginated Apex Art Gallery posts with per-viewer state and weekly spotlight."""
    now = now or timezone.now()
    category = _validate_gallery_category(category)
    offset = decode_gallery_cursor(cursor)
    limit = max(1, min(limit, 30))

    if cursor is None:
        ver = _cache_get(APEX_GALLERY_CACHE_VER_KEY, 1)
        cache_key = f"apex:gallery:page1:{category}:{lane}:{limit}:v{ver}"
        cached_page = _cache_get(cache_key)
        if cached_page is None:
            page = _load_gallery_page(category, lane, offset, limit, now)
            _cache_set(cache_key, page, settings.APEX_GALLERY_PAGE_CACHE_TTL)
            if viewer is not None and viewer.is_authenticated:
                page = _filter_page(page, viewer)
        else:
            page = _filter_page(cached_page, viewer)
    else:
        page = _filter_page(_load_gallery_page(category, lane, offset, limit, now), viewer)
    # A page with nothing left on it would look like the end of the gallery.
    for _ in range(MAX_EMPTY_PAGES):
        if page["items"] or page["next_cursor"] is None:
            break
        offset += limit
        page = _filter_page(_load_gallery_page(category, lane, offset, limit, now), viewer)

    return {
        "spotlight": get_current_spotlight(now=now),
        "items": _overlay_gallery_viewer_state(page, viewer),
        "next_cursor": page["next_cursor"],
    }


def _validate_hof_scope(scope: str) -> None:
    """Allow "all" and any existing category, active or not, so old scopes stay readable."""
    if scope != "all" and not PostCategory.objects.filter(slug=scope).exists():
        raise RuleViolation("unknown_scope", "Unknown scope.", 404)


def _closed_period_key(period_type: PeriodType, period_key: str | None, now: datetime) -> str:
    """Return the requested period key, or the latest closed one, rejecting bad or open periods."""
    if period_key is None:
        return latest_closed_period_key(period_type, now)
    if not is_valid_period_key(period_type, period_key):
        raise RuleViolation("invalid_period_key", "Invalid period key.", 422)
    if period_bounds(period_type, period_key)[1] > now:
        raise RuleViolation("period_not_closed", "Period not closed yet.", 404)
    return period_key


def _hof_cached_rows(key: str, load: Callable[[], list[dict]]) -> list[dict]:
    """Return the rows cached under `key`, or load and cache them until the next HoF write.

    Rows are stored with the cache version read before loading, and only used while it is still
    current, so a slow reader can't bring back rows that a write has just replaced. The keys have
    no TTL, so empty results aren't stored: anyone can ask for any past period.
    """
    try:
        found = cache.get_many([APEX_HOF_CACHE_VER_KEY, key])
    except Exception:
        logger.exception("Cache read failed for %s; falling back to Postgres", key)
        return load()
    version = found.get(APEX_HOF_CACHE_VER_KEY)
    cached = found.get(key)
    if cached is not None and cached["version"] == version:
        return cached["rows"]
    rows = load()
    if rows:
        _cache_set(key, {"version": version, "rows": rows}, None)
    return rows


def _hof_rows(period_type: PeriodType, period_key: str, scope: str) -> list[dict]:
    """One period's raw published entries in rank order."""
    _validate_hof_scope(scope)
    return list(
        HallOfFameEntry.objects.filter(
            period_type=period_type,
            period_key=period_key,
            scope=scope,
            status=HallOfFameEntry.Status.PUBLISHED,
        )
        .order_by("rank")
        .values(
            "rank",
            "score",
            "shards",
            "comments",
            "snapshot",
            "post_id",
            "author_id",
            "awarded_at",
            "clan_id",
            "clan_name",
            "clan_tag",
        )
    )


def _clans_by_id(rows: list[dict]) -> dict[int, Clan]:
    """The credited clans as they are now. Rows cached before there was a credit have no id."""
    clan_ids = {row.get("clan_id") for row in rows} - {None}
    return Clan.objects.in_bulk(clan_ids) if clan_ids else {}


def _hof_clan_out(row: dict, clans: dict[int, Clan]) -> dict | None:
    """The clan as it is now while it is active, and by its recorded name once it is gone. None
    while an admin has suspended it."""
    clan = clans.get(row.get("clan_id"))
    if clan is not None and clan.status == Clan.Status.ACTIVE:
        return clan_mini(clan)
    if clan is not None and clan.status == Clan.Status.SUSPENDED:
        return None
    if not row.get("clan_name"):
        return None
    return {"slug": None, "name": row["clan_name"], "tag": row["clan_tag"], "crest_url": ""}


def _private_author_ids(rows: list[dict], posts: dict[int, Post], viewer) -> set[int]:
    """Authors who are private now, or hidden from the viewer, which looks the same. `posts` come
    from with_viewer_state. Only authors of deleted posts need an extra query."""
    private = {
        post.author_id
        for post in posts.values()
        if post.author.is_private or not getattr(post, "viewer_sees_author", True)
    }
    unloaded = {
        row["author_id"]
        for row in rows
        if row["post_id"] not in posts and row["author_id"] is not None
    }
    if unloaded:
        users = get_user_model().objects.filter(id__in=unloaded)
        users = users.exclude(Q(is_private=False) & not_hidden_q(viewer))
        private.update(users.values_list("id", flat=True))
    return private


def get_hall_of_fame(
    *,
    viewer,
    period_type: PeriodType = "weekly",
    period_key: str | None = None,
    scope: str = "all",
    now: datetime | None = None,
) -> dict:
    """Return one closed period's winners with live posts and per-viewer state.

    Deletion and privacy are checked on every request, never cached, so they apply at once.
    """
    period_key = _closed_period_key(period_type, period_key, now or timezone.now())
    rows = _hof_cached_rows(
        hof_entries_key(period_type, period_key, scope),
        partial(_hof_rows, period_type, period_key, scope),
    )

    post_ids = [row["post_id"] for row in rows if row["post_id"] is not None]
    posts: dict[int, Post] = {}
    if post_ids:
        posts = {
            post.id: post
            for post in with_viewer_state(Post.objects.filter(id__in=post_ids), viewer)
            .select_related("author", "category", "clan")
            .prefetch_related("poll_options")
        }
    private_ids = _private_author_ids(rows, posts, viewer)
    clans = _clans_by_id(rows)

    visible = [post for post in posts.values() if post.author_id not in private_ids]
    sharded_ids, bookmarked_ids, vote_map, hidden_comments = annotated_viewer_state(visible)
    champion_map = champion_summaries_for_posts([post.id for post in visible])
    items = [
        _serialize_feed_post(
            post,
            sharded_ids=sharded_ids,
            bookmarked_ids=bookmarked_ids,
            vote_map=vote_map,
            champion_map=champion_map,
        )
        for post in visible
    ]
    _overlay_live_post_shards(items, visible, viewer)
    leave_out_hidden_comments(items, [post.id for post in visible], hidden_comments)
    live_items = {post.id: item for post, item in zip(visible, items, strict=True)}

    entries = []
    for row in rows:
        post = posts.get(row["post_id"])
        # The live author wins over the one recorded when the entry was written.
        author_id = post.author_id if post is not None else row["author_id"]
        is_private = author_id in private_ids
        # Without a post or a recorded flag nobody knows, so the image counts as a spoiler.
        is_spoiler = (
            post.is_spoiler if post is not None else row["snapshot"].get("is_spoiler", True)
        )
        entries.append(
            {
                "rank": row["rank"],
                "score": row["score"],
                "shards": row["shards"],
                "comments": row["comments"],
                "awarded_at": row["awarded_at"],
                "post": live_items.get(row["post_id"]),
                "snapshot": {
                    **row["snapshot"],
                    "is_spoiler": is_spoiler,
                    **(PRIVATE_CREATOR if is_private else {}),
                },
                "post_removed": post is None,
                "private_creator": is_private,
                "clan": None if is_private else _hof_clan_out(row, clans),
            }
        )
    return {
        "period_type": period_type,
        "period_key": period_key,
        "scope": scope,
        "entries": entries,
    }


def _load_hof_periods(period_type: PeriodType, scope: str, before: str | None) -> list[dict]:
    """Published periods, newest first: one more than the largest page to detect a next page."""
    _validate_hof_scope(scope)
    qs = HallOfFameEntry.objects.filter(
        period_type=period_type, scope=scope, status=HallOfFameEntry.Status.PUBLISHED
    )
    if before is not None:
        qs = qs.filter(period_key__lt=before)
    return list(
        qs.order_by("-period_key")
        .values("period_key")
        .annotate(entry_count=Count("id"))[: MAX_HOF_PERIODS + 1]
    )


def list_hof_periods(
    *,
    period_type: PeriodType = "weekly",
    scope: str = "all",
    cursor: str | None = None,
    limit: int = 20,
) -> dict:
    """Return the periods that have winners, newest first; `cursor` is the last key seen."""
    limit = max(1, min(limit, MAX_HOF_PERIODS))
    if cursor is not None and not is_valid_period_key(period_type, cursor):
        raise RuleViolation("invalid_cursor", "Invalid cursor.", 400)

    load = partial(_load_hof_periods, period_type, scope, cursor)
    rows = load() if cursor else _hof_cached_rows(hof_periods_key(period_type, scope), load)

    items = rows[:limit]
    return {
        "items": items,
        "next_cursor": items[-1]["period_key"] if len(rows) > limit else None,
    }
