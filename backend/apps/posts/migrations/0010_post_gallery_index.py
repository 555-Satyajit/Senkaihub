from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("posts", "0009_apex_models"),
    ]

    operations = [
        AddIndexConcurrently(
            model_name="post",
            index=models.Index(
                condition=models.Q(("include_in_gallery", True)),
                fields=["category", "-created_at"],
                name="idx_post_gallery",
            ),
        ),
    ]
