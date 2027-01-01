"""What open tabs are told, and above all who isn't."""

import json

import pytest
from django.utils import timezone

from apps.chat.events import _announce_message
from apps.chat.models import ChatRoom
from apps.chat.tests.helpers import ChatApi, main_room, make_room, say
from apps.clans.models import ClanMembership
from apps.clans.role_services import kick_member
from apps.clans.tests.api_client import Api
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.realtime.publisher import clan_channel, user_channel
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
MARKER = "marker-for-officers-only"


@pytest.fixture
def commit(published, django_capture_on_commit_callbacks):
    """Runs a request as its own transaction; returns (response, events)."""

    def run(call, *args, **kwargs):
        published.clear()
        with django_capture_on_commit_callbacks(execute=True):
            response = call(*args, **kwargs)
        return response, [event for event in published() if event[1].startswith("chat.")]

    return run


def test_an_open_room_uses_the_clans_channel(clan, member, commit):
    room = main_room(clan)
    response, events = commit(ChatApi(member).send, room.pk, "hi")
    [(channel, type, data)] = events
    assert (channel, type) == (clan_channel(clan.pk), "chat.message")
    # The same as the response, whose times are rounded to milliseconds.
    assert {**data, "created_at": None} == {**response.json(), "created_at": None}


def test_a_retry_is_not_announced_again(clan, member, commit):
    room, api = main_room(clan), ChatApi(member)
    response, _ = commit(api.send, room.pk, "hi")
    _, events = commit(api.send, room.pk, "hi", response.json()["client_id"])
    assert events == []


def test_deleting(clan, member, commit):
    message = say(main_room(clan), member, "regret")
    _, events = commit(ChatApi(member).delete, message.pk)
    data = {"id": message.pk, "room_id": message.room_id}
    assert events == [(clan_channel(clan.pk), "chat.deleted", data)]
    _, events = commit(ChatApi(member).delete, message.pk)
    assert events == []


def test_a_restricted_room_uses_the_channels_of_those_allowed(
    clan, leader, co_leader, officer, member, commit
):
    leader_of(make_clan())
    room = make_room(clan, min_role="officer")
    allowed = sorted(user_channel(user.pk) for user in (leader, co_leader, officer))
    response, events = commit(ChatApi(officer).send, room.pk, MARKER)
    assert sorted(channel for channel, _, _ in events) == allowed
    _, events = commit(ChatApi(officer).delete, response.json()["id"])
    assert sorted(channel for channel, _, _ in events) == allowed


def test_the_audience_is_read_after_the_commit(clan, leader, officer, member, commit):
    """The room is restricted between the insert and the event."""
    room = make_room(clan)
    message = say(room, officer, MARKER)
    ChatRoom.objects.filter(pk=room.pk).update(min_role="officer")
    _, events = commit(_announce_message, message.pk)
    channels = {channel for channel, _, _ in events}
    assert channels == {user_channel(leader.pk), user_channel(officer.pk)}


def test_a_message_deleted_before_its_event_has_no_text(clan, member, commit):
    message = say(main_room(clan), member, MARKER, deleted_at=timezone.now())
    _, [(_, _, data)] = commit(_announce_message, message.pk)
    assert data["deleted"] and MARKER not in json.dumps(data)


def test_a_quote_of_a_deleted_message_has_no_text(clan, leader, member, commit):
    room = main_room(clan)
    quoted = say(room, member, MARKER)
    ChatApi(member).delete(quoted.pk)
    response, events = commit(ChatApi(leader).send, room.pk, "?", reply_to=quoted.pk)
    assert response.json()["reply_to"]["deleted"]
    assert MARKER not in response.content.decode() + json.dumps(events)


def test_restricted_text_reaches_nobody_else(clan, leader, officer, member, commit):
    """Asks for everything as each person who may not read the room, and looks for its text."""
    main_room(clan)
    kicked = add_user(clan, "officer")
    demoted = add_user(clan, "officer")
    outsider, rival = UserFactory(), leader_of(make_clan())
    room = make_room(clan, "officers", min_role="officer")
    first = say(room, officer, MARKER)
    kick_member(leader, clan.slug, kicked.username)
    ClanMembership.objects.filter(user=demoted).update(role="member")

    sent, events = commit(ChatApi(officer).send, room.pk, MARKER, reply_to=first.pk)
    assert sent.status_code == 200 and MARKER in json.dumps(events)  # so the test can find it
    may_listen = {user_channel(leader.pk), user_channel(officer.pk)}
    assert {channel for channel, _, data in events if MARKER in json.dumps(data)} == may_listen

    for user in (member, demoted, kicked, outsider, rival):
        api, clans = ChatApi(user), Api(user)
        responses = [
            api.rooms(clan),
            api.messages(room.pk),
            api.messages(room.pk, after=0),
            api.messages(room.pk, before=sent.json()["id"]),
            api.send(room.pk, MARKER[:5], sent.json()["client_id"]),
            api.send(main_room(clan).pk, "x", reply_to=first.pk),
            api.read(room.pk, first.pk),
            api.update_room(room.pk, min_role="member"),
            api.archive_room(room.pk),
            api.delete(first.pk),
            api.report(first.pk),
            clans.get(clan.slug),
            clans.get(f"{clan.slug}/members"),
            clans.get(f"{clan.slug}/events"),
            clans.client.get("/api/notifications/"),
        ]
        for response in responses:
            assert MARKER not in response.content.decode()
            assert "officers" not in response.content.decode()
