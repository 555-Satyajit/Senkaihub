from django.db import migrations
from django.db.models import Count, F, Sum

BATCH_SIZE = 1000


def backfill_shards_earned(apps, schema_editor):
    User = apps.get_model("users", "User")
    Post = apps.get_model("posts", "Post")
    PostComment = apps.get_model("posts", "PostComment")
    CommentSoulShard = apps.get_model("posts", "CommentSoulShard")

    post_totals = dict(
        Post.objects.values("author_id")
        .annotate(total=Sum("apex_shards_count"))
        .values_list("author_id", "total")
    )
    comment_totals = dict(
        CommentSoulShard.objects.filter(comment__is_deleted=False)
        .exclude(user_id=F("comment__author_id"))
        .values("comment__author_id")
        .annotate(total=Count("pk"))
        .values_list("comment__author_id", "total")
    )
    comment_author_ids = set(
        PostComment.objects.values_list("author_id", flat=True).distinct()
    )

    user_ids = sorted(set(post_totals) | comment_author_ids | set(comment_totals))
    batch = []
    for uid in user_ids:
        total = (post_totals.get(uid) or 0) + comment_totals.get(uid, 0)
        batch.append(User(pk=uid, shards_earned=total))
        if len(batch) >= BATCH_SIZE:
            User.objects.bulk_update(batch, ["shards_earned"], batch_size=BATCH_SIZE)
            batch.clear()
    if batch:
        User.objects.bulk_update(batch, ["shards_earned"], batch_size=BATCH_SIZE)


class Migration(migrations.Migration):
    # Commit each batch independently so users_user is never locked across the full backfill.
    atomic = False

    dependencies = [
        ("users", "0005_follow_model"),
        ("posts", "0008_backfill_apex_shards_count"),
    ]

    operations = [
        migrations.RunPython(backfill_shards_earned, migrations.RunPython.noop),
    ]
