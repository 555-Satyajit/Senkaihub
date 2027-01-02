"""Valkey write-behind state for Soul Shards and post views.

Each shard set holds the ids of users who sharded a post or comment, plus a sentinel member.
The sentinel keeps the set alive when the last user unshards: Valkey deletes empty sets, and a
missing set would be re-seeded from PostgreSQL before the flush task has caught up.
"""

import logging

from django.core.cache import cache

logger = logging.getLogger(__name__)

SEEDED = "seeded"  # sentinel member; never a user id
DIRTY_POSTS = "shards:dirty_posts"
DIRTY_COMMENTS = "shards:dirty_comments"
DIRTY_VIEWS = "views:dirty_posts"
# Shard event log for anomaly checks: a capped stream per post that expires after 30 days.
SHARD_LOG_MAXLEN = 5000
SHARD_LOG_TTL = 30 * 24 * 60 * 60
SCAN_BATCH = 1000


def get_client():
    """Return the raw Valkey client if the cache is Valkey-backed, else None (LocMem in tests)."""
    try:
        if hasattr(cache, "_cache") and hasattr(cache._cache, "get_client"):
            return cache._cache.get_client()
        from django_redis import get_redis_connection

        return get_redis_connection("default")
    except Exception:
        return None


def post_key(post_id: int | str) -> str:
    return f"shards:post:{post_id}:users"


def comment_key(comment_id: int | str) -> str:
    return f"shards:comment:{comment_id}:users"


def view_delta_key(post_id: int) -> str:
    return f"views:post:{post_id}:delta"


def shard_log_key(post_id: int | str) -> str:
    return f"shards:log:{post_id}"


def log_shard_event(r, post_id: int, user_id: int, ip_hash: str, sharded: bool) -> None:
    """Append one shard toggle to the post's capped stream. Never raises: it's evidence only."""
    key = shard_log_key(post_id)
    try:
        pipe = r.pipeline()
        pipe.xadd(
            key,
            {"user": str(user_id), "ip": ip_hash, "op": "add" if sharded else "remove"},
            maxlen=SHARD_LOG_MAXLEN,
            approximate=True,
        )
        pipe.expire(key, SHARD_LOG_TTL)
        pipe.execute()
    except Exception:
        logger.warning("Could not log shard event for post %s", post_id, exc_info=True)


def _text(value) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def toggle(r, key: str, user_id: int, load_user_ids) -> tuple[bool, int]:
    """Flip user_id's membership; seed from load_user_ids() the first time. Returns (on, count)."""
    if not r.exists(key):
        r.sadd(key, SEEDED, *[str(uid) for uid in load_user_ids()])
    else:
        r.sadd(key, SEEDED)  # sets created before the sentinel existed
    uid = str(user_id)
    if r.srem(key, uid):
        sharded = False
    else:
        r.sadd(key, uid)
        sharded = True
    return sharded, int(r.scard(key)) - 1


def live_state(r, keys: dict[int, str], viewer_id: int | None) -> dict[int, tuple[int, bool]]:
    """(count, viewer_has_sharded) for every id whose set is seeded, in one round trip."""
    ids = list(keys)
    if not ids:
        return {}
    pipe = r.pipeline()
    for obj_id in ids:
        key = keys[obj_id]
        pipe.exists(key)
        pipe.scard(key)
        pipe.sismember(key, SEEDED)
        pipe.sismember(key, str(viewer_id) if viewer_id else "")
    results = pipe.execute()
    state: dict[int, tuple[int, bool]] = {}
    for i, obj_id in enumerate(ids):
        exists, card, has_sentinel, is_member = results[i * 4 : i * 4 + 4]
        if exists:
            count = int(card) - (1 if has_sentinel else 0)
            state[obj_id] = (count, bool(viewer_id) and bool(is_member))
    return state


def members(r, key: str) -> set[int]:
    """User ids in a shard set, without the sentinel."""
    return {int(_text(m)) for m in r.smembers(key) if _text(m) != SEEDED}


def pop_dirty(r, dirty_key: str, count: int) -> list[int]:
    return [int(_text(raw)) for raw in (r.spop(dirty_key, count) or [])]


def forget_user(r, user_id: int) -> None:
    """Take an erased account out of every shard set and event log.

    Reads all of them, so it is for background tasks. The flush then corrects the counts of the
    sets that changed.
    """
    uid = str(user_id)
    sets = ((post_key("*"), DIRTY_POSTS), (comment_key("*"), DIRTY_COMMENTS))
    for pattern, dirty_key in sets:
        for key in r.scan_iter(match=pattern, count=SCAN_BATCH):
            if r.srem(key, uid):
                r.sadd(dirty_key, _text(key).split(":")[2])
    for key in r.scan_iter(match=shard_log_key("*"), count=SCAN_BATCH):
        own = [
            event_id
            for event_id, fields in r.xrange(key)
            if uid in (_text(v) for k, v in fields.items() if _text(k) == "user")
        ]
        if own:
            r.xdel(key, *own)
