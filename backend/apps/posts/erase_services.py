"""Taking an erased account out of other people's posts, comments and polls, and out of the Hall of
Fame. Its own posts go with the account (apps.users.erase_services).

Each post, comment or poll has its own short transaction, in which its counter is counted again
from the rows that are left. So it can stop anywhere and go on the next day.
"""

from functools import partial

from django.db import transaction
from django.db.models import Count, IntegerField, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce

from apps.media import storage
from apps.media.models import MediaUpload
from apps.users.services import recompute_shards_earned

from . import shard_store
from .apex_services import invalidate_hof_cache
from .models import (
    CommentSoulShard,
    HallOfFameEntry,
    PollOption,
    PollVote,
    Post,
    PostComment,
    SoulShard,
)
from .services import _bump_post_comments_cache_version


def take_back_interactions(user) -> None:
    """Remove their Soul Shards, votes and comments from what others posted."""
    if (r := shard_store.get_client()) is not None:
        # First, or the next flush would write the shards back from there.
        shard_store.forget_user(r, user.pk)
    for post_id in _ids(SoulShard.objects.filter(user=user), "post"):
        _take_back_shard(user, post_id)
    for comment_id in _ids(CommentSoulShard.objects.filter(user=user), "comment"):
        _take_back_comment_shard(user, comment_id)
    for option_id in _ids(PollVote.objects.filter(user=user), "option"):
        _take_back_vote(user, option_id)
    for post_id in _ids(PostComment.objects.filter(author=user), "post"):
        _delete_comments(user, post_id)


def _ids(rows: QuerySet, field: str) -> list[int]:
    return list(rows.order_by(field).values_list(field, flat=True).distinct())


def _take_back_shard(user, post_id: int) -> None:
    with transaction.atomic():
        post = Post.objects.select_for_update(no_key=True).only("author_id").get(pk=post_id)
        SoulShard.objects.filter(user=user, post=post).delete()
        counts = SoulShard.objects.filter(post=post).aggregate(
            likes_count=Count("pk"), apex_shards_count=Count("pk", filter=Q(counts_for_apex=True))
        )
        Post.objects.filter(pk=post_id).update(**counts)
        recompute_shards_earned(post.author_id)


def _take_back_comment_shard(user, comment_id: int) -> None:
    with transaction.atomic():
        comment = (
            PostComment.objects.select_for_update(no_key=True)
            .only("author_id", "post_id")
            .get(pk=comment_id)
        )
        CommentSoulShard.objects.filter(user=user, comment=comment).delete()
        left = CommentSoulShard.objects.filter(comment=comment).count()
        PostComment.objects.filter(pk=comment_id).update(like_count=left)
        recompute_shards_earned(comment.author_id)
        transaction.on_commit(partial(_bump_post_comments_cache_version, comment.post_id))


def _take_back_vote(user, option_id: int) -> None:
    with transaction.atomic():
        PollOption.objects.select_for_update(no_key=True).get(pk=option_id)
        PollVote.objects.filter(user=user, option=option_id).delete()
        left = PollVote.objects.filter(option=option_id).count()
        PollOption.objects.filter(pk=option_id).update(votes_count=left)


def _delete_comments(user, post_id: int) -> None:
    """Delete rather than empty them: a row would still say who wrote it. Replies to them stay."""
    with transaction.atomic():
        on_post = PostComment.objects.filter(post=post_id)
        own = on_post.filter(author=user)
        answered = set(own.exclude(reply_to=None).values_list("reply_to", flat=True))
        touched = Q(author=user) | Q(reply_to__in=own.values("pk")) | Q(pk__in=answered)
        # Comments before their post, as in posts.services.
        list(
            on_post.filter(touched)
            .select_for_update(of=("self",), no_key=True)
            .order_by("pk")
            .values("pk")
        )
        Post.objects.select_for_update(no_key=True).get(pk=post_id)
        own.delete()
        replies = (
            PostComment.objects.filter(reply_to=OuterRef("pk"))
            .order_by()
            .values("reply_to")
            .annotate(n=Count("pk"))
            .values("n")
        )
        PostComment.objects.filter(pk__in=answered).update(
            reply_count=Coalesce(Subquery(replies, output_field=IntegerField()), 0)
        )
        Post.objects.filter(pk=post_id).update(
            comments_count=on_post.filter(is_deleted=False).count()
        )
        transaction.on_commit(partial(_bump_post_comments_cache_version, post_id))


def delete_old_images(user) -> None:
    """Images from before uploads were recorded: only the posts and winners still have their
    addresses. Storage errors propagate."""
    posts = Post.objects.filter(author=user).values_list("image_url", "thumbnail_url")
    winners = _won_by(user).values_list("snapshot__image_url", "snapshot__thumbnail_url")
    keys = {
        storage.key_from_public_url(url) for row in (*posts, *winners) for url in row if url
    } - {None}
    for key in sorted(keys):
        # An address could be typed in back then, so it may be somebody else's file.
        url = storage.public_url(key)
        is_shared = (
            not key.startswith("posts/")
            or MediaUpload.objects.filter(Q(result_key=key) | Q(thumb_key=key)).exists()
            or Post.objects.exclude(author=user)
            .filter(Q(image_url=url) | Q(thumbnail_url=url))
            .exists()
        )
        if not is_shared:
            storage.delete(key)


def _won_by(user) -> QuerySet[HallOfFameEntry]:
    return HallOfFameEntry.objects.filter(Q(author=user) | Q(post__author=user))


def leave_hall_of_fame(user) -> None:
    """Their places stay, with the numbers and the category, but without them and their artwork.

    The caller is in a transaction.
    """
    kept = ("category_slug", "category_name", "is_spoiler")
    entries = list(_won_by(user).select_for_update(of=("self",), no_key=True).order_by("pk"))
    for entry in entries:
        entry.snapshot = {key: entry.snapshot[key] for key in kept if key in entry.snapshot}
        entry.author = None
        transaction.on_commit(
            partial(invalidate_hof_cache, entry.period_type, entry.period_key, [entry.scope], [])
        )
    HallOfFameEntry.objects.bulk_update(entries, ["snapshot", "author"])
