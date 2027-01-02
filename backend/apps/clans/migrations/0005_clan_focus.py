import django.db.models.deletion
from django.db import migrations, models

# The tags that were fixed in the code until now, in the order they were shown.
TAGS = [
    ("art", "Art"),
    ("cosplay", "Cosplay"),
    ("theory", "Theory"),
    ("watch_along", "Watch-along"),
    ("general", "General"),
]


def to_rows(apps, schema_editor):
    Clan = apps.get_model("clans", "Clan")
    ClanFocus = apps.get_model("clans", "ClanFocus")
    for order, (slug, name) in enumerate(TAGS):
        focus = ClanFocus.objects.create(slug=slug, name=name, order=order)
        Clan.objects.filter(old_focus=slug).update(focus=focus)


def to_text(apps, schema_editor):
    Clan = apps.get_model("clans", "Clan")
    known = [slug for slug, _ in TAGS]
    # A tag added since then has no place in the old column: those clans become "general".
    for slug in known:
        Clan.objects.filter(focus__slug=slug).update(old_focus=slug)


class Migration(migrations.Migration):

    dependencies = [
        ("clans", "0004_chat_mute"),
    ]

    operations = [
        migrations.CreateModel(
            name="ClanFocus",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=40, unique=True)),
                ("slug", models.SlugField(max_length=40, unique=True)),
                ("is_active", models.BooleanField(default=True)),
                ("order", models.PositiveIntegerField(default=0)),
            ],
            options={
                "verbose_name_plural": "clan focuses",
                "ordering": ["order", "name"],
            },
        ),
        migrations.RenameField(model_name="clan", old_name="focus", new_name="old_focus"),
        migrations.AddField(
            model_name="clan",
            name="focus",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="clans",
                to="clans.clanfocus",
            ),
        ),
        migrations.RunPython(to_rows, to_text),
        migrations.AlterField(
            model_name="clan",
            name="focus",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="clans",
                to="clans.clanfocus",
            ),
        ),
        migrations.RemoveField(model_name="clan", name="old_focus"),
    ]
