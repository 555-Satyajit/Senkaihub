from django.db import migrations

# Clan features that aren't built yet. `seed_flags` used to create every flag switched on.
UNBUILT = ("clans.chat", "clans.wars", "clans.vaults")


def turn_off_unbuilt_clan_flags(apps, schema_editor):
    apps.get_model("flags", "FeatureFlag").objects.filter(key__in=UNBUILT).update(is_enabled=False)


class Migration(migrations.Migration):

    dependencies = [
        ("flags", "0001_initial"),
    ]

    operations = [
        # Nothing to undo: which of them were on before isn't recorded.
        migrations.RunPython(turn_off_unbuilt_clan_flags, migrations.RunPython.noop),
    ]
