from django.db import migrations
from django.db.models import Count, F

BATCH_SIZE = 1000


def backfill_apex_shards_count(apps, schema_editor):
    Post = apps.get_model("posts", "Post")
    SoulShard = apps.get_model("posts", "SoulShard")

    # Only posts with at least one non-self shard need updating; the column defaults to 0.
    counts_qs = (
        SoulShard.objects.exclude(user_id=F("post__author_id"))
        .values("post_id")
        .annotate(total=Count("pk"))
        .order_by("post_id")
    )

    batch = []
    for row in counts_qs.iterator(chunk_size=BATCH_SIZE):
        batch.append(Post(pk=row["post_id"], apex_shards_count=row["total"]))
        if len(batch) >= BATCH_SIZE:
            Post.objects.bulk_update(batch, ["apex_shards_count"], batch_size=BATCH_SIZE)
            batch.clear()
    if batch:
        Post.objects.bulk_update(batch, ["apex_shards_count"], batch_size=BATCH_SIZE)


class Migration(migrations.Migration):
    # Commit each batch independently so posts_post is never locked across the full backfill.
    atomic = False

    dependencies = [
        ("posts", "0007_post_apex_shards_count"),
    ]

    operations = [
        migrations.RunPython(backfill_apex_shards_count, migrations.RunPython.noop),
    ]
