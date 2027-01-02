import logging
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import NamedTuple
from uuid import UUID

from django.conf import settings
from django.core.cache import cache
from django.db.models import Case, Count, Exists, F, OuterRef, Q, QuerySet, Subquery, Value, When
from django.db.models.functions import Coalesce
from ninja.errors import HttpError

from apps.clans import access
from apps.clans.models import Clan, ClanMembership
from apps.clans.permissions import roles_with
from apps.clans.selectors import clan_mini
from apps.flags.services import is_feature_enabled
from apps.tracker.models import UserProgress
from apps.tracker.selectors import unit_name
from apps.users.models import Follow
from apps.users.visibility import hidden_among, not_hidden_q
from common.cursors import decode_time_cursor, encode_cursor
from common.errors import RuleViolation, VaultLockOut

from . import shard_store
from .admin import CATEGORIES_CACHE_KEY
from .apex_champions import champion_summaries_for_posts
from .apex_keys import gallery_zset_key
from .apex_status import apex_allowed_q, not_banned_q, provenance_apex_q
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
logger = logging.getLogger(__name__)


def list_active_categories() -> list[PostCategory]:
    """Return active post categories ordered for display, cached in Valkey."""
    try:
        cached = cache.get(CATEGORIES_CACHE_KEY)
    except Exception:
        logger.exception("Failed to read active categories cache; falling back to Postgres")
        cached = None
    if cached is not None:
        return cached
    categories = list(PostCategory.objects.filter(is_active=True).order_by("order", "name"))
    try:
        cache.set(CATEGORIES_CACHE_KEY, categories, CATEGORIES_CACHE_TTL)
    except Exception:
        logger.exception("Failed to write active categories cache")
    return categories


def _visibility_q(viewer) -> Q:
    """The posts `viewer` may see. The only copy of this rule: everything that reads posts for
    someone filters with it, and answers 404 for the rest.

    - Authors see their own posts.
    - Public posts are for everyone, except that a private account's are for its followers only.
    - Members-only posts are for the clan's current members, whatever the author's account.
    - One in a spoiler vault opens only once the member's progress reaches its `unlock_unit`, and
      only while the vault is open. Nobody can get past a confirmed total, so reaching that is
      enough too; `unlock_unit_now` names the unit that results.
    - A sealed war entry is for those who choose the clan's lineup, until the war is published.
    - Two people with a block between them see nothing of each other's, except that sealed entry:
      blocks don't change wars.
    - Nobody sees anything of an account that waits to be erased.
    """
    public = Q(audience=Post.Audience.PUBLIC)
    if not viewer or not viewer.is_authenticated:
        return public & Q(author__is_private=False) & not_hidden_q(None, "author")
    following_ids = Follow.objects.filter(follower=viewer).values_list("following_id", flat=True)
    reachable = not_hidden_q(viewer, "author")
    visible = Q(author=viewer) | (
        reachable & public & (Q(author__is_private=False) | Q(author_id__in=following_ids))
    )
    clan_id, role = ClanMembership.objects.filter(user=viewer).values_list(
        "clan_id", "role"
    ).first() or (None, None)
    # Never compare with None: that becomes IS NULL, which matches every members-only post that
    # was taken out of its clan.
    if clan_id is not None:
        reached = UserProgress.objects.filter(
            Q(unit__gte=OuterRef("unlock_unit"))
            | Q(series__total_confirmed=True, unit__gte=F("series__total_units")),
            user=viewer,
            series=OuterRef("vault__series"),
        )
        open_vault = Q(vault__clan_id=clan_id, vault__archived_at__isnull=True)
        visible |= (
            reachable
            & Q(audience=Post.Audience.CLAN, clan_id=clan_id)
            & (Q(vault__isnull=True) | (open_vault & Q(Exists(reached))))
        )
        if role in roles_with("manage_war"):
            visible |= Q(audience=Post.Audience.SEALED, clan_id=clan_id) & not_hidden_q(
                None, "author"
            )
    return visible


def unlock_unit_now() -> Case:
    """The unit that opens a vault post by _visibility_q: its own, or a lower confirmed total."""
    return Case(
        When(
            vault__series__total_confirmed=True,
            vault__series__total_units__lt=F("unlock_unit"),
            then=F("vault__series__total_units"),
        ),
        default=F("unlock_unit"),
    )


def serialize_post_clan(post: Post) -> dict | None:
    """The clan to show on a post. Needs select_related("clan").

    Only active clans, for every viewer alike: cached pages are shared, and a name or crest that
    an admin hid by suspending the clan must not live on in its posts.
    """
    clan = post.clan
    return clan_mini(clan) if clan is not None and clan.status == Clan.Status.ACTIVE else None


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
    is_boosted: bool = False,
    champion_map: dict[int, dict] | None = None,
) -> dict:
    return {
        "public_id": post.public_id,
        "author": _serialize_author(post.author),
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
        "is_apex_gallery": bool(post.include_in_gallery and post.category.is_gallery_eligible),
        "is_boosted": is_boosted,
        "apex_champion": (champion_map or {}).get(post.id),
        "provenance": post.provenance,
        "source_url": post.source_url,
        "is_verified_oc": post.is_verified_oc,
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


def _viewer_id(viewer) -> int | None:
    return viewer.id if viewer and getattr(viewer, "is_authenticated", False) else None


class ViewerState(NamedTuple):
    """What depends on who looks, by post id."""

    sharded_ids: set[int]
    bookmarked_ids: set[int]
    vote_map: dict[int, int]
    hidden_comments: dict[int, int]  # how many are by people hidden from the viewer


def _viewer_state(viewer, posts: Iterable[Post | int]) -> ViewerState:
    """`viewer`'s state across `posts`, in one query."""
    post_ids = [p if isinstance(p, int) else p.id for p in posts]
    if not post_ids:
        return ViewerState(set(), set(), {}, {})
    return annotated_viewer_state(
        with_viewer_state(Post.objects.filter(id__in=post_ids), viewer).only("id")
    )


def with_viewer_state(posts: QuerySet[Post], viewer) -> QuerySet[Post]:
    """Annotate what _viewer_state looks up, to save its three queries.

    Read the annotations back with annotated_viewer_state. Two more say whether the author is
    hidden from the viewer, and how many comments by hidden people there are. Logged out, only
    these two are there.
    """
    hidden_comments = (
        PostComment.objects.filter(post_id=OuterRef("pk"), is_deleted=False)
        .exclude(not_hidden_q(viewer, "author"))
        .order_by()
        .values("post_id")
        .annotate(n=Count("pk"))
        .values("n")
    )
    posts = posts.annotate(
        viewer_sees_author=Case(
            When(not_hidden_q(viewer, "author"), then=Value(True)), default=Value(False)
        ),
        viewer_hidden_comments=Coalesce(Subquery(hidden_comments), 0),
    )
    viewer_id = _viewer_id(viewer)
    if viewer_id is None:
        return posts
    of_viewer = {"user_id": viewer_id, "post_id": OuterRef("pk")}
    return posts.annotate(
        viewer_sharded=Exists(SoulShard.objects.filter(**of_viewer)),
        viewer_bookmarked=Exists(PostBookmark.objects.filter(**of_viewer)),
        viewer_vote=Subquery(PollVote.objects.filter(**of_viewer).values("option_id")[:1]),
    )


def annotated_viewer_state(posts: Iterable[Post]) -> ViewerState:
    """_viewer_state's result, read from posts loaded through with_viewer_state."""
    posts = list(posts)
    return ViewerState(
        {p.id for p in posts if getattr(p, "viewer_sharded", False)},
        {p.id for p in posts if getattr(p, "viewer_bookmarked", False)},
        {p.id: vote for p in posts if (vote := getattr(p, "viewer_vote", None)) is not None},
        {p.id: n for p in posts if (n := getattr(p, "viewer_hidden_comments", 0))},
    )


def leave_out_hidden_comments(
    items: list[dict], post_ids: list[int], hidden_comments: dict[int, int]
) -> None:
    """Count only the comments the viewer can read, or the number would tell them that some are
    kept from them."""
    for post_id, item in zip(post_ids, items, strict=True):
        item["comments_count"] = max(item["comments_count"] - hidden_comments.get(post_id, 0), 0)


def _overlay_live_post_shards_by_id(items: list[dict], post_ids: list[int], viewer) -> None:
    """Replace DB shard counts/flags with pending Valkey state (the flush lags behind toggles)."""
    if not post_ids:
        return
    try:
        r = shard_store.get_client()
        if r is None:
            return
        state = shard_store.live_state(
            r, {pid: shard_store.post_key(pid) for pid in post_ids}, _viewer_id(viewer)
        )
    except Exception:
        logger.exception("Failed to overlay live post shards from Valkey")
        return
    for post_id, item in zip(post_ids, items, strict=True):
        if post_id in state:
            item["likes_count"], item["is_sharded"] = state[post_id]


def _overlay_live_post_shards(items: list[dict], posts: list[Post], viewer) -> None:
    """Replace DB shard counts/flags with pending Valkey state for Post instances."""
    _overlay_live_post_shards_by_id(items, [p.id for p in posts], viewer)


def _select_boosted_post(viewer, page_ids: set[int], visible: Q) -> Post | None:
    """Pick the highest-ranked trending gallery post eligible for the feed discovery boost.

    `visible` is the viewer's _visibility_q, which the feed has already built.

    Returns None on any Valkey outage, missing client, or empty eligible pool so
    GET /api/posts/ never fails because of boost lookup. Uses at most 2 DB queries.
    """
    pool_size = max(0, int(getattr(settings, "APEX_BOOST_POOL_SIZE", 20)))
    if pool_size <= 0:
        return None

    try:
        r = shard_store.get_client()
        if r is None:
            return None
        raw_ids = r.zrevrange(gallery_zset_key("all", "trending"), 0, pool_size - 1)
    except Exception:
        logger.exception("Failed to read Apex gallery boost pool from Valkey; skipping boost")
        return None

    candidate_ids: list[int] = []
    for raw in raw_ids:
        try:
            pid = int(raw)
        except (TypeError, ValueError):
            continue
        if pid not in page_ids and pid not in candidate_ids:
            candidate_ids.append(pid)

    if not candidate_ids:
        return None

    viewer_id = _viewer_id(viewer)
    live_unsharded: set[int] = set()
    if viewer_id is not None:
        try:
            live = shard_store.live_state(
                r, {pid: shard_store.post_key(pid) for pid in candidate_ids}, viewer_id
            )
        except Exception:
            logger.exception("Failed to check live shard state for Apex boost; skipping boost")
            return None
        live_sharded = {pid for pid, (_, sharded) in live.items() if sharded}
        live_unsharded = {pid for pid, (_, sharded) in live.items() if not sharded}
        if live_sharded:
            candidate_ids = [pid for pid in candidate_ids if pid not in live_sharded]
            if not candidate_ids:
                return None

    rank_order = Case(
        *[When(id=pid, then=idx) for idx, pid in enumerate(candidate_ids)],
        default=len(candidate_ids),
    )
    qs = (
        Post.objects.filter(
            id__in=candidate_ids,
            author__is_active=True,
            include_in_gallery=True,
            category__is_active=True,
            category__is_gallery_eligible=True,
        )
        .exclude(image_url="")
        .filter(visible, not_banned_q(), apex_allowed_q(), provenance_apex_q())
        .select_related("author", "category", "clan")
        .prefetch_related("poll_options")
    )
    if viewer_id is not None:
        qs = qs.exclude(author_id=viewer_id)
        sharded_subq = Exists(SoulShard.objects.filter(user_id=viewer_id, post_id=OuterRef("pk")))
        if live_unsharded:
            qs = qs.exclude(sharded_subq & ~Q(id__in=live_unsharded))
        else:
            qs = qs.exclude(sharded_subq)

    return qs.order_by(rank_order).first()


def unsealed() -> Q:
    """Leaves out war entries that are still secret. No list of posts shows them, not even to
    their author: they are in the war's own list of entries."""
    return ~Q(audience=Post.Audience.SEALED)


def feed_query(visible: Q) -> QuerySet[Post]:
    """Posts matching `visible` with everything serialize_feed needs, in two queries."""
    return (
        Post.objects.filter(visible)
        .select_related("author", "category", "clan")
        .prefetch_related("poll_options")
        .distinct()
    )


def serialize_feed(posts: list[Post], viewer, *, boosted_index: int | None = None) -> list[dict]:
    """Posts from feed_query as FeedPostOut, with the viewer's own state and live counts."""
    sharded_ids, bookmarked_ids, vote_map, hidden_comments = _viewer_state(viewer, posts)
    champion_map = champion_summaries_for_posts([p.id for p in posts])
    items = [
        _serialize_feed_post(
            p,
            sharded_ids=sharded_ids,
            bookmarked_ids=bookmarked_ids,
            vote_map=vote_map,
            is_boosted=idx == boosted_index,
            champion_map=champion_map,
        )
        for idx, p in enumerate(posts)
    ]
    _overlay_live_post_shards(items, posts, viewer)
    leave_out_hidden_comments(items, [p.id for p in posts], hidden_comments)
    return items


def list_feed_posts(
    *,
    viewer,
    cursor: str | None = None,
    category_slug: str | None = None,
    clan_slug: str | None = None,
    author_username: str | None = None,
    limit: int = 10,
) -> dict:
    """Return cursor-paginated feed posts with zero N+1 queries.

    Vault posts appear only in their vault, for their author too. Sealed ones appear nowhere.
    """
    limit = max(1, min(limit, 30))
    visible = _visibility_q(viewer) & Q(vault__isnull=True) & unsealed()
    qs = feed_query(visible)

    if category_slug:
        qs = qs.filter(category__slug=category_slug)
    if clan_slug:
        # By id: a disbanded clan can share its slug with a newer one.
        clan, _ = access.visible_clan(clan_slug, viewer)
        qs = qs.filter(clan_id=clan.pk)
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

    boosted_post: Post | None = None
    if cursor is None and category_slug is None and clan_slug is None and author_username is None:
        boosted_post = _select_boosted_post(viewer, {p.id for p in posts}, visible)

    all_posts = list(posts)
    slot_idx: int | None = None
    if boosted_post is not None:
        slot_idx = min(max(0, int(getattr(settings, "APEX_BOOST_SLOT_INDEX", 3))), len(all_posts))
        all_posts.insert(slot_idx, boosted_post)

    return {
        "items": serialize_feed(all_posts, viewer, boosted_index=slot_idx),
        "next_cursor": next_cursor,
    }


SAVED_PER_PAGE = 10


def list_saved_posts(user, cursor: str | None = None) -> dict:
    """The posts `user` saved and may still see, the latest saved first. A post held or excluded
    for a broken rule is left out too; it comes back if it is released."""
    posts = Post.objects.filter(
        _visibility_q(user) & unsealed(), apex_status=Post.ApexStatus.ELIGIBLE
    )
    saved = PostBookmark.objects.filter(user=user, post__in=posts)
    if cursor:
        before, last_id = decode_time_cursor(cursor, "saved")
        saved = saved.filter(Q(created_at__lt=before) | Q(created_at=before, pk__lt=last_id))
    found = list(saved.order_by("-created_at", "-pk")[: SAVED_PER_PAGE + 1])
    page = found[:SAVED_PER_PAGE]
    by_id = {post.pk: post for post in feed_query(Q(pk__in=[row.post_id for row in page]))}
    return {
        # One deleted between the two queries is missing.
        "items": serialize_feed([by_id[r.post_id] for r in page if r.post_id in by_id], user),
        "next_cursor": encode_cursor("saved", page[-1].created_at, page[-1].pk)
        if len(found) > SAVED_PER_PAGE
        else None,
    }


def _vault_locked(viewer, public_id: UUID) -> RuleViolation | None:
    """The answer for a member whose progress doesn't reach this post yet.

    For a post that _visibility_q has refused. None for everyone else, who must not learn that
    the post exists. Names the series and the unit, and nothing of the post.
    """
    if _viewer_id(viewer) is None or not is_feature_enabled("clans.vaults"):
        return None
    lock = (
        Post.objects.filter(
            not_hidden_q(viewer, "author"),
            public_id=public_id,
            vault__archived_at__isnull=True,
            vault__clan__memberships__user=viewer,
        )
        .values(
            "vault_id",
            unit=unlock_unit_now(),
            clan_slug=F("vault__clan__slug"),
            series_title=F("vault__series__title"),
            series_kind=F("vault__series__kind"),
        )
        .first()
    )
    if lock is None:
        return None
    lock["unlock_unit"] = lock.pop("unit")
    unit = f"{unit_name(lock['series_kind'])} {lock['unlock_unit']}"
    return RuleViolation(
        "vault_locked",
        f"Locked until you reach {unit} of {lock['series_title']}.",
        status=403,
        vault=VaultLockOut(**lock),
    )


def get_post_detail(*, viewer, public_id: UUID) -> dict:
    """Return a single post with comments, 404 if the viewer may not see it.

    Members who are behind in its vault get 403 `vault_locked` instead.
    """
    post = (
        Post.objects.filter(_visibility_q(viewer), public_id=public_id)
        .select_related("author", "category", "clan")
        .prefetch_related("poll_options")
        .distinct()
        .first()
    )
    if post is None:
        raise _vault_locked(viewer, public_id) or HttpError(404, "Post not found.")

    sharded_ids, bookmarked_ids, vote_map, hidden_comments = _viewer_state(viewer, [post])
    champion_map = champion_summaries_for_posts([post.id])
    data = _serialize_feed_post(
        post,
        sharded_ids=sharded_ids,
        bookmarked_ids=bookmarked_ids,
        vote_map=vote_map,
        champion_map=champion_map,
    )
    _overlay_live_post_shards([data], [post], viewer)
    leave_out_hidden_comments([data], [post.id], hidden_comments)
    comments = list(
        post.comments.filter(not_hidden_q(viewer, "author")).select_related(
            "author", "reply_to", "reply_to__author"
        )[:50]
    )
    hidden = hidden_among(viewer, (c.reply_to.author_id for c in comments if c.reply_to))
    data["comments"] = [serialize_comment(c, hidden) for c in comments]
    _leave_out_hidden_replies(data["comments"], viewer)
    return data


def serialize_comment(c: PostComment, hidden: Collection[int] = ()) -> dict:
    """Serialize a PostComment with optional WhatsApp-style reply_to preview.

    Somebody in `hidden` isn't quoted: the reply then stands on its own.
    """
    reply_to_data = None
    if c.reply_to is not None and c.reply_to.author_id not in hidden:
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
        "is_sharded": False,
        "reply_to": reply_to_data,
        "created_at": c.created_at,
    }


def list_post_comments(
    viewer,
    public_id: UUID,
    cursor: str | None = None,
    limit: int = 20,
) -> dict:
    """Return keyset-paginated comments for a post.

    The page itself is the same for every viewer, so it is cached briefly under a versioned key;
    live shard counts and the viewer's own `is_sharded` flags are overlaid on every request.
    When somebody hidden from the viewer is on it, the viewer gets a page of their own, which is
    as long as any other and is never cached.
    """
    from .services import _get_visible_post_or_404

    post = _get_visible_post_or_404(viewer, public_id)
    limit = max(1, min(limit, 50))
    ver = cache.get(f"post_comments_ver:{post.id}", 1)
    cache_key = f"post_comments:{post.id}:v{ver}:{cursor or 'start'}:{limit}"
    page = cache.get(cache_key)
    if page is None or "people" not in page:  # cached by older code
        page = _load_comment_page(post, cursor, limit)
        cache.set(cache_key, page, timeout=15)
    if hidden_among(viewer, page["people"]):
        page = _load_comment_page(post, cursor, limit, viewer, is_shared=False)
    items = _overlay_viewer_comment_shards(page["items"], viewer)
    _leave_out_hidden_replies(items, viewer)
    return {
        "items": items,
        "next_cursor": page["next_cursor"],
    }


def _leave_out_hidden_replies(items: list[dict], viewer) -> None:
    """leave_out_hidden_comments, for the replies to each comment. Deleted ones count here too."""
    with_replies = [item["id"] for item in items if item["reply_count"]]
    if not with_replies:
        return
    counts = dict(
        PostComment.objects.filter(reply_to_id__in=with_replies)
        .exclude(not_hidden_q(viewer, "author"))
        .order_by()
        .values_list("reply_to_id")
        .annotate(Count("pk"))
    )
    for item in items:
        item["reply_count"] = max(item["reply_count"] - counts.get(item["id"], 0), 0)


def _overlay_viewer_comment_shards(items: list[dict], viewer) -> list[dict]:
    """Copy cached comment dicts with live like counts and this viewer's is_sharded flags."""
    items = [dict(item) for item in items]
    if not items:
        return items
    viewer_id = _viewer_id(viewer)
    ids = [item["id"] for item in items]
    r = shard_store.get_client()
    live = (
        shard_store.live_state(r, {cid: shard_store.comment_key(cid) for cid in ids}, viewer_id)
        if r is not None
        else {}
    )
    db_sharded: set[int] = set()
    db_ids = [cid for cid in ids if cid not in live]
    if viewer_id and db_ids:
        db_sharded = set(
            CommentSoulShard.objects.filter(user_id=viewer_id, comment_id__in=db_ids).values_list(
                "comment_id", flat=True
            )
        )
    for item in items:
        if item["id"] in live:
            item["like_count"], item["is_sharded"] = live[item["id"]]
        else:
            item["is_sharded"] = item["id"] in db_sharded
    return items


def _load_comment_page(
    post: Post, cursor: str | None, limit: int, viewer=None, *, is_shared: bool = True
) -> dict:
    """One page of comments (is_sharded is filled in per request). A shared one is the same for
    everybody, with everything on it; otherwise people hidden from the viewer are left out.

    `people` are the ids of everybody who wrote or is quoted on it.
    """
    import base64

    qs = (
        PostComment.objects.filter(post=post)
        .filter(Q() if is_shared else not_hidden_q(viewer, "author"))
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

    next_cursor = None
    if has_more and page_rows:
        last = page_rows[-1]
        token = f"{last.created_at.isoformat()}|{last.id}"
        next_cursor = base64.urlsafe_b64encode(token.encode("utf-8")).decode("ascii")

    quoted = {c.reply_to.author_id for c in page_rows if c.reply_to is not None}
    hidden = set() if is_shared else hidden_among(viewer, quoted)
    return {
        "items": [serialize_comment(c, hidden) for c in page_rows],
        "next_cursor": next_cursor,
        "people": quoted | {c.author_id for c in page_rows},
    }


@dataclass(frozen=True)
class ShardEvent:
    at: datetime
    user_id: int
    ip_hash: str
    op: str  # "add" | "remove"


def shard_events(post_id: int, since: datetime) -> list[ShardEvent]:
    """Shard toggles on a post since `since`, oldest first, from the 30-day Valkey log.

    Empty without Valkey (the sync path doesn't log). A shared ip_hash is evidence only:
    carrier-grade NAT puts many real users behind one IP.
    """
    r = shard_store.get_client()
    if r is None:
        return []
    start = f"{int(since.timestamp() * 1000)}-0"
    events = []
    for raw_id, fields in r.xrange(shard_store.shard_log_key(post_id), min=start, max="+"):
        data = {shard_store._text(k): shard_store._text(v) for k, v in fields.items()}
        millis = int(shard_store._text(raw_id).split("-", 1)[0])
        at = datetime.fromtimestamp(millis / 1000, tz=UTC)
        if at < since:  # the stream id is in whole ms; `since` may fall between two
            continue
        events.append(
            ShardEvent(
                at=at,
                user_id=int(data["user"]),
                ip_hash=data.get("ip", ""),
                op=data["op"],
            )
        )
    return events
