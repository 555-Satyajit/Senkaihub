"""Who may enter, make, change and close which room."""

from datetime import timedelta
from importlib import import_module

import pytest
from django.apps import apps
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.chat.models import ChatReadState, ChatRoom
from apps.chat.tests.helpers import ChatApi, main_room, make_room, say
from apps.clans.models import Clan, ClanMembership
from apps.clans.services import create_clan
from apps.clans.tests.api_client import error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.flags.models import FeatureFlag
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
HUGE = 2**70


def _names(response) -> list[str]:
    return [room["name"] for room in response.json()["rooms"]]


@pytest.mark.usefixtures("clan_focus")
def test_a_new_clan_has_its_main_room():
    clan = create_clan(UserFactory(trust_level=1), name="New Dawn", tag="ND")
    room = clan.chat_rooms.get()
    assert (room.name, room.is_main, room.min_role) == ("general", True, "member")


def test_the_migration_adds_the_missing_main_rooms():
    migration = import_module("apps.chat.migrations.0002_main_rooms")
    old, with_room, gone = make_clan(), make_clan(), make_clan(status="disbanded")
    suspended = make_clan(status="suspended")
    main_room(with_room)
    migration.add_main_rooms(apps, None)
    migration.add_main_rooms(apps, None)  # again changes nothing
    counts = {c.pk: c.chat_rooms.filter(is_main=True).count() for c in Clan.objects.all()}
    assert counts == {old.pk: 1, with_room.pk: 1, suspended.pk: 1, gone.pk: 0}


def test_rooms_by_role(clan, leader, co_leader, officer, member):
    main_room(clan)
    for role in ("leader", "co_leader", "officer", "member"):
        make_room(clan, role.replace("_", "-"), min_role=role)
    make_room(clan, "closed", archived_at=timezone.now())
    assert _names(ChatApi(member).rooms(clan)) == ["general", "member"]
    assert _names(ChatApi(officer).rooms(clan)) == ["general", "member", "officer"]
    assert _names(ChatApi(co_leader).rooms(clan)) == [
        "general",
        "co-leader",
        "member",
        "officer",
    ]
    assert len(_names(ChatApi(leader).rooms(clan))) == 5


def test_outsiders_find_no_room(clan, member):
    room = main_room(clan)
    message = say(room, member)
    for user in (UserFactory(), leader_of(make_clan())):
        api = ChatApi(user)
        not_found = (404, "room_not_found")
        assert error(api.rooms(clan)) == not_found
        assert error(api.create_room(clan)) == not_found
        assert error(api.update_room(room.pk, name="mine")) == not_found
        assert error(api.archive_room(room.pk)) == not_found
        assert error(api.messages(room.pk)) == not_found
        assert error(api.send(room.pk)) == not_found
        assert error(api.read(room.pk, message.pk)) == not_found
        assert error(api.delete(message.pk)) == (404, "message_not_found")
        assert error(api.report(message.pk)) == (404, "message_not_found")
    assert ChatApi().rooms(clan).status_code == 401
    assert ChatApi().messages(room.pk).status_code == 401


def test_ids_that_dont_exist(member):
    api = ChatApi(member)
    for pk in (0, -1, 999_999, HUGE):
        assert error(api.messages(pk)) == (404, "room_not_found")
        assert error(api.send(pk)) == (404, "room_not_found")
        assert error(api.delete(pk)) == (404, "message_not_found")
        assert error(api.report(pk)) == (404, "message_not_found")


def test_create_a_room(clan, co_leader, member, officer):
    response = ChatApi(co_leader).create_room(
        clan, "spoiler-talk", description="  Tom & Jerry ", min_role="officer"
    )
    assert response.status_code == 201
    assert response.json() == {
        "id": ChatRoom.objects.get().pk,
        "name": "spoiler-talk",
        "description": "Tom & Jerry",
        "min_role": "officer",
        "is_main": False,
        "unread_count": 0,
        "last_message": None,
    }
    for user in (member, officer):
        assert error(ChatApi(user).create_room(clan, "mine")) == (403, "insufficient_role")


@pytest.mark.parametrize("name", ["a", "x" * 31, "Art", "a b", "a_b", "é-room", "art\n-x", ""])
def test_bad_names(clan, leader, name):
    assert error(ChatApi(leader).create_room(clan, name)) == (400, "invalid_name")


def test_blocked_terms(clan, leader):
    api = ChatApi(leader)
    assert error(api.create_room(clan, "f-u-c-k")) == (400, "not_allowed")
    assert error(api.create_room(clan, "ok", description="fuck")) == (400, "not_allowed")


def test_names_are_unique_while_open(clan, leader):
    api = ChatApi(leader)
    first = api.create_room(clan).json()["id"]
    assert error(api.create_room(clan)) == (409, "room_exists")
    other = api.create_room(clan, "other").json()["id"]
    assert error(api.update_room(other, name="art")) == (409, "room_exists")
    assert api.update_room(first, name="art").status_code == 200  # its own name
    assert api.archive_room(first).status_code == 204
    assert api.create_room(clan).status_code == 201


def test_five_rooms_besides_the_main_one(clan, leader):
    main_room(clan)
    api = ChatApi(leader)
    ids = [api.create_room(clan, f"room-{n}").json()["id"] for n in range(5)]
    assert error(api.create_room(clan, "one-more")) == (409, "too_many_rooms")
    api.archive_room(ids[0])
    assert api.create_room(clan, "one-more").status_code == 201


def test_nobody_makes_a_room_above_their_own_role(clan, co_leader):
    api = ChatApi(co_leader)
    assert error(api.create_room(clan, min_role="leader")) == (403, "insufficient_role")
    room = api.create_room(clan, min_role="co_leader").json()["id"]
    assert error(api.update_room(room, min_role="leader")) == (403, "insufficient_role")
    assert ChatRoom.objects.get(pk=room).min_role == "co_leader"


def test_a_co_leader_cannot_touch_the_leaders_room(clan, co_leader):
    room = make_room(clan, min_role="leader")
    api = ChatApi(co_leader)
    assert error(api.update_room(room.pk, min_role="member")) == (404, "room_not_found")
    assert error(api.archive_room(room.pk)) == (404, "room_not_found")


def test_the_main_room_stays_open(clan, leader):
    room, api = main_room(clan), ChatApi(leader)
    assert error(api.archive_room(room.pk)) == (400, "main_room")
    assert error(api.update_room(room.pk, min_role="officer")) == (400, "main_room")
    assert api.update_room(room.pk, name="lobby", min_role="member").json()["name"] == "lobby"


def test_an_archived_room_is_gone(clan, leader):
    room, api = make_room(clan), ChatApi(leader)
    api.archive_room(room.pk)
    assert error(api.messages(room.pk)) == (404, "room_not_found")
    assert error(api.send(room.pk)) == (404, "room_not_found")


def test_null_is_not_a_value(clan, leader):
    room = make_room(clan)
    assert ChatApi(leader).update_room(room.pk, name=None).status_code == 422


def test_suspended_clan_is_read_only(clan, leader, member):
    room = make_room(clan)
    mine, other = say(room, leader), say(room, member)
    Clan.objects.filter(pk=clan.pk).update(status="suspended")
    api = ChatApi(leader)
    suspended = (403, "clan_suspended")
    assert error(api.create_room(clan, "new")) == suspended
    assert error(api.update_room(room.pk, name="new")) == suspended
    assert error(api.archive_room(room.pk)) == suspended
    assert error(api.send(room.pk)) == suspended
    assert error(api.delete(other.pk)) == suspended
    assert error(api.mute(clan, member)) == suspended
    assert error(api.unmute(clan, member)) == suspended
    # Looking, reporting and taking back one's own words still work.
    assert api.rooms(clan).status_code == 200
    assert len(api.messages(room.pk).json()["items"]) == 2
    assert api.read(room.pk, other.pk).status_code == 204
    assert api.report(other.pk).status_code == 204
    assert api.delete(mine.pk).status_code == 204


def test_everything_is_off_with_the_flag(clan, leader):
    room = main_room(clan)
    message = say(room, leader)
    FeatureFlag.objects.create(key="clans.chat", name="Clan chat", is_enabled=False)
    cache.clear()
    api = ChatApi(leader)
    responses = [
        api.rooms(clan),
        api.create_room(clan),
        api.update_room(room.pk, name="x1"),
        api.archive_room(room.pk),
        api.messages(room.pk),
        api.send(room.pk),
        api.read(room.pk, message.pk),
        api.delete(message.pk),
        api.report(message.pk),
        api.mute(clan, leader),
        api.unmute(clan, leader),
    ]
    assert {error(response) for response in responses} == {(400, "FEATURE_DISABLED")}


# --- Unread counts -------------------------------------------------------------------------------


def _unread(user, clan) -> int:
    return ChatApi(user).rooms(clan).json()["rooms"][0]["unread_count"]


def test_unread_leaves_out_own_and_deleted_messages(clan, leader, member):
    room = main_room(clan)
    say(room, member)
    say(room, leader, deleted_at=timezone.now())
    first, _ = say(room, leader), say(room, leader)
    assert _unread(member, clan) == 2
    ChatApi(member).read(room.pk, first.pk)
    assert _unread(member, clan) == 1


def test_a_new_member_starts_without_unread_messages(clan, leader):
    room = main_room(clan)
    for _ in range(3):
        say(room, leader)
    newcomer = add_user(clan)
    assert _unread(newcomer, clan) == 0
    say(room, leader)
    assert _unread(newcomer, clan) == 1
    # They may still read what was said before.
    assert len(ChatApi(newcomer).messages(room.pk).json()["items"]) == 4


def test_coming_back_starts_afresh(clan, leader, member):
    room = main_room(clan)
    ChatApi(member).read(room.pk, say(room, leader).pk)
    membership = ClanMembership.objects.get(user=member)
    membership.delete()
    say(room, leader)
    ClanMembership.objects.create(clan=clan, user=member)
    assert _unread(member, clan) == 0


def test_unread_stops_at_99(clan, leader, member):
    room = main_room(clan)
    ClanMembership.objects.update(joined_at=timezone.now() - timedelta(days=1))
    for _ in range(105):
        say(room, leader)
    assert _unread(member, clan) == 99


def test_read_never_moves_backwards(clan, leader, member):
    room, api = main_room(clan), ChatApi(member)
    first, second = say(room, leader), say(room, leader)
    assert api.read(room.pk, second.pk).status_code == 204
    assert api.read(room.pk, first.pk).status_code == 204
    assert ChatReadState.objects.get().last_read_id == second.pk


def test_read_needs_a_message_of_that_room(clan, leader, member):
    room, other = main_room(clan), make_room(clan)
    elsewhere = say(other, leader)
    for pk in (elsewhere.pk, 0, -5, HUGE):
        assert error(ChatApi(member).read(room.pk, pk)) == (404, "message_not_found")
    assert not ChatReadState.objects.filter(last_read_id__gt=0).exists()


def test_last_message(clan, leader, member):
    room = main_room(clan)
    say(room, leader, "first")
    say(room, leader, "last words")
    last = ChatApi(member).rooms(clan).json()["rooms"][0]["last_message"]
    assert (last["body"], last["author"]["username"]) == ("last words", leader.username)


def test_listing_rooms_takes_the_same_queries_for_any_number(
    clan, leader, member, django_assert_num_queries
):
    def fill(names):
        for name in names:
            room = make_room(clan, name)
            quoted = say(room, leader)
            for _ in range(3):
                say(room, leader, reply_to=quoted)
            ChatReadState.objects.create(room=room, user=member, last_read_id=quoted.pk)

    api = ChatApi(member)
    api.rooms(clan)  # fills the caches
    fill(["one"])
    with CaptureQueriesContext(connection) as one:
        assert len(api.rooms(clan).json()["rooms"]) == 1
    fill(["two", "three", "four", "five", "six"])
    with django_assert_num_queries(len(one)):
        rooms = api.rooms(clan).json()["rooms"]
    assert [room["unread_count"] for room in rooms] == [3] * 6
