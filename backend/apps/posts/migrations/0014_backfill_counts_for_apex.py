from django.db import migrations
from django.db.models import F

BATCH_SIZE = 5000


def grandfather_existing_shards(apps, schema_editor):
    """Shards recorded before the trust gate keep counting, unless they are the author's own.

    This matches how Post.apex_shards_count was computed so far, so no counter changes.
    """
    SoulShard = apps.get_model("posts", "SoulShard")
    pending = SoulShard.objects.exclude(user_id=F("post__author_id")).order_by("pk")
    last_pk = 0
    while True:
        batch = list(pending.filter(pk__gt=last_pk).values_list("pk", flat=True)[:BATCH_SIZE])
        if not batch:
            return
        SoulShard.objects.filter(pk__in=batch).update(counts_for_apex=True)
        last_pk = batch[-1]


class Migration(migrations.Migration):
    # Commit each batch on its own so the table is never locked across the full backfill.
    atomic = False

    dependencies = [
        ("posts", "0013_soulshard_counts_for_apex"),
    ]

    operations = [
        migrations.RunPython(grandfather_existing_shards, migrations.RunPython.noop),
    ]
