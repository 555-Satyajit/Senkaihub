"""Give every clan that has none its main room. New clans get theirs when they are created."""

from django.db import migrations


def add_main_rooms(apps, schema_editor):
    Clan = apps.get_model("clans", "Clan")
    ChatRoom = apps.get_model("chat", "ChatRoom")
    clans = Clan.objects.exclude(status="disbanded").exclude(chat_rooms__is_main=True)
    ChatRoom.objects.bulk_create(
        [ChatRoom(clan=clan, name="general", is_main=True) for clan in clans.iterator()],
        batch_size=500,
    )


class Migration(migrations.Migration):
    dependencies = [("chat", "0001_initial"), ("clans", "0004_chat_mute")]

    operations = [migrations.RunPython(add_main_rooms, migrations.RunPython.noop)]
