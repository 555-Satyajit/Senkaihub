"""Sending and paging: nothing twice, nothing lost, nothing changed on the way."""

import json
from unittest import mock
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.chat.models import ChatMessage
from apps.chat.tests.helpers import ChatApi, main_room, make_room, say
from apps.clans.models import Clan, ClanMembership
from apps.clans.tests.api_client import error
from apps.clans.tests.factories import add_user, make_clan

pytestmark = pytest.mark.django_db


@pytest.fixture
def room(clan):
    return main_room(clan)


@pytest.fixture
def api(member):
    return ChatApi(member)


def test_send(room, api, member):
    client_id = uuid4()
    response = api.send(room.pk, "  Hi\nthere  ", client_id)
    message = ChatMessage.objects.get()
    assert response.status_code == 200
    body = response.json()
    assert body.pop("created_at")
    assert body == {
        "id": message.pk,
        "room_id": room.pk,
        "client_id": str(client_id),
        "author": {
            "username": member.username,
            "display_name": member.display_name,
            "avatar_url": member.avatar_url,
        },
        "body": "Hi\nthere",
        "reply_to": None,
        "deleted": False,
    }


@pytest.mark.parametrize(
    "text",
    ["a<b and b>c", "<script>alert(1)</script>", "Tom &amp; Jerry", "👩‍👩‍👧 家族", "x" * 1000],
)
def test_the_text_stays_as_typed(room, api, text):
    assert api.send(room.pk, text).json()["body"] == text


def test_nul_characters_are_dropped(room, api):
    assert api.send(room.pk, "a\x00b").json()["body"] == "ab"


@pytest.mark.parametrize("text", ["", "  \n ", "\u200b", "\x00", "x" * 1001])
def test_blank_or_too_long(room, api, text):
    assert error(api.send(room.pk, text)) == (422, "validation_error")


def test_half_an_emoji_is_refused(room, api):
    """A lone surrogate is valid JSON, and can't be stored."""
    response = api.client.post(
        f"/api/chat/rooms/{room.pk}/messages",
        json.dumps({"body": "\ud83d", "client_id": str(uuid4())}),
        content_type="application/json",
    )
    assert response.status_code == 422


def test_a_retry_returns_the_same_message(room, api):
    client_id = uuid4()
    first, second = api.send(room.pk, "one", client_id), api.send(room.pk, "one", client_id)
    assert (first.status_code, second.status_code) == (200, 200)
    assert first.json() == second.json()
    assert ChatMessage.objects.count() == 1


def test_a_retry_works_when_sending_no_longer_does(room, api, clan, member, settings):
    client_id = uuid4()
    sent = api.send(room.pk, "one", client_id).json()
    settings.CHAT_RATE_MESSAGES = 0
    api.send(room.pk)
    assert error(api.send(room.pk)) == (429, "slow_down")
    assert api.send(room.pk, "one", client_id).json() == sent
    until = timezone.now() + timezone.timedelta(hours=1)
    ClanMembership.objects.filter(user=member).update(muted_until=until)
    assert error(api.send(room.pk)) == (403, "muted")
    assert api.send(room.pk, "one", client_id).json() == sent
    Clan.objects.filter(pk=clan.pk).update(status="suspended")
    assert error(api.send(room.pk)) == (403, "clan_suspended")
    assert api.send(room.pk, "one", client_id).json() == sent


def test_a_retry_of_a_deleted_message_has_no_text(room, api):
    client_id = uuid4()
    sent = api.send(room.pk, "regret", client_id).json()
    api.delete(sent["id"])
    again = api.send(room.pk, "regret", client_id).json()
    assert (again["id"], again["deleted"], again["body"]) == (sent["id"], True, None)


def test_the_same_client_id_in_another_room_is_refused(room, api, clan, leader):
    secret = make_room(clan, min_role="officer")
    client_id = uuid4()
    officer = add_user(clan, "officer")
    ChatApi(officer).send(secret.pk, "marker-secret", client_id)
    ClanMembership.objects.filter(user=officer).update(role="member")
    response = ChatApi(officer).send(room.pk, "hello", client_id)
    assert error(response) == (409, "client_id_used")
    assert "marker-secret" not in response.content.decode()


def test_two_people_may_use_the_same_client_id(room, api, leader):
    client_id = uuid4()
    assert api.send(room.pk, client_id=client_id).status_code == 200
    assert ChatApi(leader).send(room.pk, client_id=client_id).status_code == 200


def test_rate_limit(room, api, leader):
    assert {api.send(room.pk).status_code for _ in range(10)} == {200}
    assert error(api.send(room.pk)) == (429, "slow_down")
    assert ChatApi(leader).send(room.pk).status_code == 200  # counted per person


def test_sending_works_without_valkey(room, api):
    down = mock.Mock()
    for name in ("add", "get", "set", "incr"):
        getattr(down, name).side_effect = ConnectionError
    with (
        mock.patch("apps.chat.message_services.cache", down),
        mock.patch("apps.flags.services.cache", down),
        mock.patch("apps.users.activity.cache", down),
    ):
        assert {api.send(room.pk).status_code for _ in range(12)} == {200}


def test_reply(room, api, leader):
    quoted = say(room, leader, "q" * 300)
    reply = api.send(room.pk, "answer", reply_to=quoted.pk).json()["reply_to"]
    assert (reply["id"], reply["body"]) == (quoted.pk, "q" * 140)
    assert reply["author"]["username"] == leader.username


def test_reply_only_within_the_room(room, api, clan, leader):
    elsewhere = say(make_room(clan, min_role="officer"), leader, "marker-secret")
    for pk in (elsewhere.pk, 0, -1, 2**70):
        response = api.send(room.pk, reply_to=pk)
        assert error(response) == (404, "message_not_found")
    assert not ChatMessage.objects.filter(room=room).exists()


# --- Paging --------------------------------------------------------------------------------------


def _ids(response) -> list[int]:
    return [item["id"] for item in response.json()["items"]]


def test_after_returns_everything_missed_in_order(room, api, leader):
    seen = say(room, leader)
    missed = [say(room, leader).pk for _ in range(120)]
    found, last, has_more = [], seen.pk, True
    while has_more:
        response = api.messages(room.pk, after=last)
        found += _ids(response)
        last, has_more = found[-1], response.json()["has_more"]
    assert found == missed


def test_before_goes_back_page_by_page(room, api, leader):
    ids = [say(room, leader).pk for _ in range(7)]
    newest = api.messages(room.pk, limit=3)
    assert (_ids(newest), newest.json()["has_more"]) == (ids[4:], True)
    older = api.messages(room.pk, limit=3, before=ids[4])
    assert (_ids(older), older.json()["has_more"]) == (ids[1:4], True)
    oldest = api.messages(room.pk, limit=3, before=ids[1])
    assert (_ids(oldest), oldest.json()["has_more"]) == (ids[:1], False)


def test_bad_paging(room, api):
    assert error(api.messages(room.pk, before=1, after=1)) == (422, "validation_error")
    for params in ({"limit": 0}, {"limit": 51}, {"after": -1}, {"after": 2**70}):
        assert api.messages(room.pk, **params).status_code == 422


def test_after_the_very_last(room, api, leader):
    last = say(room, leader)
    assert api.messages(room.pk, after=last.pk).json() == {"items": [], "has_more": False}


def test_messages_take_the_same_queries_for_any_number(
    room, api, leader, django_assert_num_queries
):
    say(room, leader)
    api.messages(room.pk)
    with CaptureQueriesContext(connection) as one:
        api.messages(room.pk)
    for _ in range(10):
        say(room, leader, reply_to=say(room, leader))
    with django_assert_num_queries(len(one)):
        assert len(_ids(api.messages(room.pk))) == 21


def test_other_clans_rooms_stay_apart(room, api):
    other = make_clan()
    assert error(api.messages(main_room(other).pk)) == (404, "room_not_found")
