from django.db import migrations


def create_switched_off(apps, schema_editor):
    """Here and not only in `seed_flags`, because a missing flag counts as on."""
    apps.get_model("flags", "FeatureFlag").objects.get_or_create(
        key="account.deletion",
        defaults={
            "name": "Delete account",
            "description": "Members can delete their account. Turn on only once a task erases it "
            "after the 30 days",
            "is_enabled": False,
        },
    )


class Migration(migrations.Migration):

    dependencies = [
        ("flags", "0002_clan_flags_start_off"),
    ]

    operations = [
        migrations.RunPython(create_switched_off, migrations.RunPython.noop),
    ]
