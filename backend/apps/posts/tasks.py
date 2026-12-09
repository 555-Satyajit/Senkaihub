from celery import shared_task
from django.db import transaction
from django.db.models import F

from .models import CommentSoulShard, Post, PostComment, SoulShard
from .services import _get_redis_client


@shared_task(ignore_result=True)
def flush_soul_shards_task() -> int:
    """Flush dirty Soul Shard sets from Valkey to PostgreSQL in batches."""
    r = _get_redis_client()
    if r is None:
        return 0

    dirty_ids = r.spop("shards:dirty_posts", 100)
    if not dirty_ids:
        return 0

    flushed = 0
    for raw_pid in dirty_ids:
        post_id = int(raw_pid)
        users_key = f"shards:post:{post_id}:users"
        user_ids = {int(uid) for uid in r.smembers(users_key)}

        with transaction.atomic():
            existing_ids = set(
                SoulShard.objects.filter(post_id=post_id).values_list("user_id", flat=True)
            )
            to_add = user_ids - existing_ids
            to_remove = existing_ids - user_ids

            if to_add:
                SoulShard.objects.bulk_create(
                    [SoulShard(post_id=post_id, user_id=uid) for uid in to_add],
                    ignore_conflicts=True,
                )
            if to_remove:
                SoulShard.objects.filter(post_id=post_id, user_id__in=to_remove).delete()

            Post.objects.filter(pk=post_id).update(likes_count=len(user_ids))
        flushed += 1

    return flushed


@shared_task(ignore_result=True)
def flush_comment_soul_shards_task() -> int:
    """Flush dirty comment Soul Shard sets from Valkey to PostgreSQL in batches."""
    r = _get_redis_client()
    if r is None:
        return 0

    dirty_ids = r.spop("shards:dirty_comments", 100)
    if not dirty_ids:
        return 0

    flushed = 0
    for raw_cid in dirty_ids:
        comment_id = int(raw_cid)
        users_key = f"shards:comment:{comment_id}:users"
        user_ids = {int(uid) for uid in r.smembers(users_key)}

        with transaction.atomic():
            existing_ids = set(
                CommentSoulShard.objects.filter(comment_id=comment_id).values_list(
                    "user_id", flat=True
                )
            )
            to_add = user_ids - existing_ids
            to_remove = existing_ids - user_ids

            if to_add:
                CommentSoulShard.objects.bulk_create(
                    [CommentSoulShard(comment_id=comment_id, user_id=uid) for uid in to_add],
                    ignore_conflicts=True,
                )
            if to_remove:
                CommentSoulShard.objects.filter(
                    comment_id=comment_id, user_id__in=to_remove
                ).delete()

            PostComment.objects.filter(pk=comment_id).update(like_count=len(user_ids))
        flushed += 1

    return flushed


@shared_task(ignore_result=True)
def flush_post_views_task() -> int:
    """Flush dirty post view deltas from Valkey to PostgreSQL in batches."""
    r = _get_redis_client()
    if r is None:
        return 0

    dirty_ids = r.spop("views:dirty_posts", 100)
    if not dirty_ids:
        return 0

    flushed = 0
    for raw_pid in dirty_ids:
        post_id = int(raw_pid)
        raw_delta = r.getdel(f"views:post:{post_id}:delta")
        delta = int(raw_delta) if raw_delta else 0
        if delta > 0:
            Post.objects.filter(pk=post_id).update(views_count=F("views_count") + delta)
            flushed += 1

    return flushed
