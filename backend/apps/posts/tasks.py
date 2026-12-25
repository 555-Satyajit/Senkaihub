import logging

from celery import shared_task
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F

from apps.users.services import recompute_shards_earned

from . import shard_store
from .apex_hof_review import publish_provisional_hof
from .apex_services import (
    GalleryLane,
    compute_latest_closed_hall_of_fame,
    pick_apex_spotlight,
    rebuild_gallery_sets,
)
from .apex_status import shard_counts_for_apex
from .models import CommentSoulShard, Post, PostComment, SoulShard
from .periods import PeriodType

logger = logging.getLogger(__name__)

BATCH_SIZE = 100
# Drain up to this many dirty ids per run, so a backlog clears instead of growing.
MAX_PER_RUN = 1000


def _drain(r, dirty_key: str):
    """Yield dirty ids in batches until the set is empty or MAX_PER_RUN is reached."""
    taken = 0
    while taken < MAX_PER_RUN:
        batch = shard_store.pop_dirty(r, dirty_key, BATCH_SIZE)
        if not batch:
            return
        taken += len(batch)
        yield from batch


def _sync_shards(
    r,
    *,
    obj_id,
    users_key,
    parent_model,
    shard_model,
    fk,
    count_field,
    gates_apex: bool = False,
) -> tuple[bool, int | None]:
    """Make the DB shard rows and counter for one post/comment match its Valkey set.

    With gates_apex, each new row also stores whether it counts for The Apex, judged by the
    sharder's trust level now; rows that already exist keep the answer they were stored with.

    Runs in its own transaction, so one failing id cannot roll back or drop the rest of the batch.
    Returns (False, None) if the sync failed and the id must be re-queued, or (True, author_id).
    """
    try:
        with transaction.atomic():
            author_id = (
                parent_model.objects.filter(pk=obj_id).values_list("author_id", flat=True).first()
            )
            if author_id is None:
                r.delete(users_key)  # deleted since it was sharded; nothing to persist
                return True, None
            user_ids = shard_store.members(r, users_key)
            # Users who deleted their account since sharding would fail the foreign key.
            trust_levels = dict(
                get_user_model().objects.filter(id__in=user_ids).values_list("id", "trust_level")
            )
            user_ids = set(trust_levels)
            existing_ids = set(
                shard_model.objects.filter(**{fk: obj_id}).values_list("user_id", flat=True)
            )
            to_add = user_ids - existing_ids
            to_remove = existing_ids - user_ids
            if to_add:
                rows = [shard_model(**{fk: obj_id, "user_id": uid}) for uid in to_add]
                if gates_apex:
                    for row in rows:
                        row.counts_for_apex = shard_counts_for_apex(
                            user_id=row.user_id,
                            trust_level=trust_levels[row.user_id],
                            author_id=author_id,
                        )
                shard_model.objects.bulk_create(rows, ignore_conflicts=True)
            if to_remove:
                shard_model.objects.filter(**{fk: obj_id, "user_id__in": to_remove}).delete()
            updates = {count_field: len(user_ids)}
            if gates_apex:
                updates["apex_shards_count"] = shard_model.objects.filter(
                    **{fk: obj_id}, counts_for_apex=True
                ).count()
            parent_model.objects.filter(pk=obj_id).update(**updates)
        return True, author_id
    except Exception:
        logger.exception("Shard flush failed for %s %s; re-queued", parent_model.__name__, obj_id)
        return False, None


def _flush_shards(r, dirty_key, key_for, **model_args) -> int:
    failed: list[str] = []
    flushed = 0
    dirty_authors: dict[int, list[str]] = {}
    for obj_id in _drain(r, dirty_key):
        ok, author_id = _sync_shards(r, obj_id=obj_id, users_key=key_for(obj_id), **model_args)
        if ok:
            flushed += 1
            if author_id is not None:
                dirty_authors.setdefault(author_id, []).append(str(obj_id))
        else:
            failed.append(str(obj_id))
    for author_id in sorted(dirty_authors):
        try:
            recompute_shards_earned(author_id)
        except Exception:
            logger.exception("Failed to recompute shards_earned for user %s", author_id)
            failed.extend(dirty_authors[author_id])
    if failed:
        r.sadd(dirty_key, *failed)  # after draining, so this run doesn't pick them up again
    return flushed


@shared_task(ignore_result=True)
def flush_soul_shards_task() -> int:
    """Flush dirty post Soul Shard sets from Valkey to PostgreSQL."""
    r = shard_store.get_client()
    if r is None:
        return 0
    return _flush_shards(
        r,
        shard_store.DIRTY_POSTS,
        shard_store.post_key,
        parent_model=Post,
        shard_model=SoulShard,
        fk="post_id",
        count_field="likes_count",
        gates_apex=True,
    )


@shared_task(ignore_result=True)
def flush_comment_soul_shards_task() -> int:
    """Flush dirty comment Soul Shard sets from Valkey to PostgreSQL."""
    r = shard_store.get_client()
    if r is None:
        return 0
    return _flush_shards(
        r,
        shard_store.DIRTY_COMMENTS,
        shard_store.comment_key,
        parent_model=PostComment,
        shard_model=CommentSoulShard,
        fk="comment_id",
        count_field="like_count",
    )


@shared_task(ignore_result=True)
def flush_post_views_task() -> int:
    """Flush dirty post view deltas from Valkey to PostgreSQL."""
    r = shard_store.get_client()
    if r is None:
        return 0

    flushed = 0
    failed = []
    for post_id in _drain(r, shard_store.DIRTY_VIEWS):
        raw_delta = r.getdel(shard_store.view_delta_key(post_id))
        delta = int(raw_delta) if raw_delta else 0
        if delta <= 0:
            continue
        try:
            Post.objects.filter(pk=post_id).update(views_count=F("views_count") + delta)
        except Exception:
            logger.exception("View flush failed for post %s; re-queued", post_id)
            r.incrby(shard_store.view_delta_key(post_id), delta)
            failed.append(str(post_id))
            continue
        flushed += 1
    if failed:
        r.sadd(shard_store.DIRTY_VIEWS, *failed)
    return flushed


@shared_task(ignore_result=True)
def compute_hall_of_fame_task(period_type: PeriodType) -> int:
    """Snapshot the latest closed Hall of Fame period for the given period_type."""
    period_key, written = compute_latest_closed_hall_of_fame(period_type)
    logger.info("Hall of Fame %s %s: wrote %d entries", period_type, period_key, written)
    _queue_finalist_checks()
    return written


def _queue_finalist_checks() -> None:
    """Start the integrity checks early in the review window. The hourly run is the fallback."""
    from apps.moderation.tasks import check_hof_finalists_task

    try:
        check_hof_finalists_task.delay()
    except Exception:
        logger.exception("Could not queue the Hall of Fame finalist checks")


@shared_task(ignore_result=True)
def publish_provisional_hof_task() -> int:
    """Hourly: publish Hall of Fame entries whose review window is over."""
    published = publish_provisional_hof()
    logger.info("Hall of Fame: published %d entries", published)
    return published


@shared_task(ignore_result=True)
def refresh_apex_gallery_scores_task(lane: GalleryLane) -> int:
    """Rebuild Apex Art Gallery Valkey sorted sets for the given lane."""
    scored = rebuild_gallery_sets(lane)
    logger.info("Apex gallery %s: scored %d posts", lane, scored)
    return scored


@shared_task(ignore_result=True)
def pick_apex_spotlight_task() -> str | None:
    """Auto-pick the Apex Gallery Category of the Week if no row exists yet."""
    spotlight = pick_apex_spotlight()
    if spotlight is None:
        logger.info("Apex spotlight: no eligible gallery posts in the last 7 days")
        return None
    logger.info(
        "Apex spotlight %s: %s (auto=%s)",
        spotlight.week_key,
        spotlight.category.slug,
        spotlight.is_auto,
    )
    return spotlight.category.slug
