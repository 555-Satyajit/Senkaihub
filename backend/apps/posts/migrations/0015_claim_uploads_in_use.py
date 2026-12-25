import json
import re

from django.db import migrations
from django.utils import timezone

BATCH_SIZE = 2000
UPLOAD_ID = re.compile(r"[0-9a-f]{32}")


def claim_uploads_in_use(apps, schema_editor):
    """Uploads used by URL before claimed_at existed look unused, and the purge would delete them.

    Files are named after their upload's id, so any id in a post or a Hall of Fame snapshot counts.
    """
    MediaUpload = apps.get_model("media", "MediaUpload")
    unclaimed = MediaUpload.objects.filter(kind="post", claimed_at__isnull=True)
    if not unclaimed.exists():
        return

    Post = apps.get_model("posts", "Post")
    HallOfFameEntry = apps.get_model("posts", "HallOfFameEntry")
    sources = [
        Post.objects.exclude(image_url="", thumbnail_url="").values_list(
            "image_url", "thumbnail_url"
        ),
        HallOfFameEntry.objects.values_list("snapshot"),
    ]
    now = timezone.now()
    for rows in sources:
        ids = set()
        for row in rows.order_by("pk").iterator(chunk_size=BATCH_SIZE):
            ids.update(UPLOAD_ID.findall(json.dumps(row)))
            if len(ids) >= BATCH_SIZE:
                unclaimed.filter(pk__in=ids).update(claimed_at=now)
                ids.clear()
        unclaimed.filter(pk__in=ids).update(claimed_at=now)


class Migration(migrations.Migration):
    dependencies = [
        ("media", "0003_upload_claimed_at"),
        ("posts", "0014_backfill_counts_for_apex"),
    ]

    operations = [
        migrations.RunPython(claim_uploads_in_use, migrations.RunPython.noop),
    ]
