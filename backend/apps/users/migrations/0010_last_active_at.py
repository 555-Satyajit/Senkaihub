from django.db import migrations, models
from django.utils import timezone


def start_counting_now(apps, schema_editor):
    """Nobody was tracked before this, so nobody may count as inactive yet."""
    apps.get_model("users", "User").objects.update(last_active_at=timezone.now())


class Migration(migrations.Migration):
    dependencies = [
        ("users", "0009_apex_banned_until"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="last_active_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(start_counting_now, migrations.RunPython.noop),
    ]
