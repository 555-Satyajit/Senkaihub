"""The stream from the browser's side: what arrives, what doesn't, and when it ends."""

import asyncio
import json
from unittest import mock

from asgiref.sync import sync_to_async
from django.test import Client, TestCase, override_settings

from apps.clans.models import Clan
from apps.clans.role_services import kick_member
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.posts import shard_store
from apps.realtime import link, registry, views
from apps.realtime.hub import get_hub
from apps.realtime.publisher import clan_channel, publish, publish_now, user_channel
from apps.realtime.tests.fake_broker import FakeBroker
from apps.users.models import User
from apps.users.session_services import sign_out_everywhere
from apps.users.tests.factories import UserFactory

URL = "/api/realtime/stream"


def only_stream():
    """The server's side of the one open stream."""
    [stream] = get_hub()._streams
    return stream


class Tab:
    """Reads one open stream."""

    def __init__(self, response):
        self.response = response
        self.chunks = aiter(response.streaming_content)

    async def next(self) -> tuple[str, dict] | str | None:
        """(event, data), a comment, or None once the stream has ended."""
        try:
            chunk = await asyncio.wait_for(anext(self.chunks), 2)
        except StopAsyncIteration:
            return None
        text = chunk.decode().removesuffix("\n\n")
        if text.startswith(":"):
            return text
        event, data = text.split("\n")
        return event.removeprefix("event: "), json.loads(data.removeprefix("data: "))


class StreamTests(TestCase):
    def setUp(self):
        self.broker = FakeBroker()
        for target, name, value in (
            (shard_store, "get_client", lambda: self.broker),
            (link, "open_connection", self.broker.open_connection),
        ):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.clan = make_clan()
        self.leader = leader_of(self.clan)
        self.member = add_user(self.clan)

    async def open(self, user) -> Tab:
        await self.async_client.aforce_login(user)
        response = await self.async_client.get(URL)
        assert response.status_code == 200, response.content
        tab = Tab(response)
        assert await tab.next() == ": connected"
        return tab

    async def run_committed(self, func, *args, **kwargs):
        def run():
            with self.captureOnCommitCallbacks(execute=True):
                func(*args, **kwargs)

        await sync_to_async(run)()

    async def test_signed_out_is_401_in_the_usual_shape(self):
        response = await self.async_client.get(URL)
        assert response.status_code == 401
        assert response.json()["code"] == "not_authenticated"

    async def test_an_unfinished_account_is_403(self):
        user = await sync_to_async(UserFactory)(date_of_birth=None)
        await self.async_client.aforce_login(user)
        response = await self.async_client.get(URL)
        assert response.status_code == 403
        assert response.json()["code"] == "onboarding_required"

    async def test_headers(self):
        tab = await self.open(self.member)
        assert tab.response["Content-Type"] == "text/event-stream"
        assert tab.response["Cache-Control"] == "no-cache"
        assert tab.response["X-Accel-Buffering"] == "no"

    async def test_works_cross_origin_with_cookies(self):
        with override_settings(CORS_ALLOWED_ORIGINS=["https://senkai.test"]):
            await self.async_client.aforce_login(self.member)
            response = await self.async_client.get(URL, headers={"origin": "https://senkai.test"})
        assert response["Access-Control-Allow-Origin"] == "https://senkai.test"
        assert response["Access-Control-Allow-Credentials"] == "true"

    async def test_events_for_the_user_and_their_clan(self):
        other_clan = await sync_to_async(make_clan)()
        tab = await self.open(self.member)
        await self.run_committed(publish, clan_channel(other_clan.pk), "x", {"n": 0})
        await self.run_committed(publish, user_channel(self.leader.pk), "x", {"n": 1})
        await self.run_committed(publish, user_channel(self.member.pk), "x", {"n": 2})
        await self.run_committed(publish, clan_channel(self.clan.pk), "x", {"line": "a\nb"})
        assert await tab.next() == ("x", {"n": 2})
        assert await tab.next() == ("x", {"line": "a\nb"})

    async def test_kicked_member_gets_nothing_after_the_kick(self):
        kicked, other = await self.open(self.member), await self.open(self.leader)
        await self.run_committed(kick_member, self.leader, self.clan.slug, self.member.username)
        await self.run_committed(publish, clan_channel(self.clan.pk), "x", {"secret": True})
        assert await kicked.next() == ("access_changed", {})
        rest = [event async for event in kicked.chunks]
        assert b"secret" not in b"".join(rest)
        # Someone still in the clan gets it, so the event did go out.
        assert await other.next() == ("x", {"secret": True})

    async def test_kicked_while_the_stream_opens(self):
        """Between reading the membership and subscribing to the clan's channel."""
        real = views._clan_id_and_disconnect

        def read_then_kick(user_id):
            clan_id = real(user_id)
            with self.captureOnCommitCallbacks(execute=True):
                kick_member(self.leader, self.clan.slug, self.member.username)
            return clan_id

        with mock.patch.object(views, "_clan_id_and_disconnect", read_then_kick):
            tab = await self.open(self.member)
        await self.run_committed(publish, clan_channel(self.clan.pk), "x", {"secret": True})
        assert await tab.next() == ("access_changed", {})
        assert await tab.next() is None

    async def test_signing_out_closes_every_stream_of_that_person(self):
        background, other = await self.open(self.member), await self.open(self.leader)
        other_browser = Client()

        def sign_out():
            other_browser.force_login(self.member)
            assert other_browser.post("/api/users/logout").status_code == 204

        await self.run_committed(sign_out)
        await self.run_committed(publish, clan_channel(self.clan.pk), "x", {"secret": True})
        assert await background.next() == ("access_changed", {})
        assert await background.next() is None
        assert await other.next() == ("x", {"secret": True})

    async def test_deactivating_an_account_closes_its_streams(self):
        tab, other = await self.open(self.member), await self.open(self.leader)
        self.member.is_active = False
        await self.run_committed(self.member.save)
        await self.run_committed(publish, clan_channel(self.clan.pk), "x", {"secret": True})
        assert await tab.next() == ("access_changed", {})
        assert await tab.next() is None
        assert await other.next() == ("x", {"secret": True})

    async def test_signed_out_or_deactivated_while_the_stream_opens(self):
        """After the request was let in, before the stream listens: the event would be missed."""
        real = views._signed_in_user

        def deactivate(request):
            User.objects.filter(pk=self.member.pk).update(is_active=False)

        def sign_out_all(request):
            sign_out_everywhere(User.objects.get(pk=self.member.pk))

        for act in (lambda request: request.session.delete(), sign_out_all, deactivate):
            await self.async_client.aforce_login(self.member)

            def let_in_then(request, act=act):
                user = real(request)
                act(request)
                return user

            with mock.patch.object(views, "_signed_in_user", let_in_then):
                response = await self.async_client.get(URL)
            assert response.status_code == 401
            assert not get_hub()._streams

    async def test_database_connections_are_closed_before_the_first_event(self):
        with mock.patch.object(views, "connections") as connections:
            await self.open(self.member)
        connections.close_all.assert_called_once_with()

    async def test_fourth_tab_closes_the_oldest(self):
        tabs = [await self.open(self.member) for _ in range(4)]
        assert await tabs[0].next() == ("replaced", {})
        assert await tabs[0].next() is None
        await self.run_committed(publish, user_channel(self.member.pk), "x", {})
        for tab in tabs[1:]:
            assert await tab.next() == ("x", {})

    async def test_every_registry_key_expires(self):
        await self.open(self.member)
        assert self.broker.data and set(self.broker.data) == set(self.broker.ttl)

    async def test_closing_the_browser_frees_everything(self):
        tab = await self.open(self.member)
        connection = self.broker.connections[0]
        assert connection.subscribed == {user_channel(self.member.pk), clan_channel(self.clan.pk)}
        await sync_to_async(tab.response.close)()
        await asyncio.sleep(0.05)
        assert connection.subscribed == set()
        assert not self.broker.data

    async def test_closing_one_tab_leaves_the_others_subscribed(self):
        first, second = await self.open(self.member), await self.open(self.member)
        await sync_to_async(first.response.close)()
        await asyncio.sleep(0.05)
        await self.run_committed(publish, clan_channel(self.clan.pk), "x", {})
        assert await second.next() == ("x", {})

    async def test_reopening_right_after_closing_is_subscribed(self):
        await self.open(self.member)
        get_hub().close(only_stream())
        second = await self.open(self.member)
        await self.run_committed(publish, clan_channel(self.clan.pk), "x", {})
        assert await second.next() == ("x", {})

    async def test_lost_valkey_ends_the_streams_and_refuses_new_ones(self):
        tab = await self.open(self.member)
        self.broker.go_down()
        assert await tab.next() is None
        response = await self.async_client.get(URL)
        assert response.status_code == 503
        assert response.json()["code"] == "service_unavailable"
        self.broker.is_down = False
        await self.open(self.member)

    @override_settings(REALTIME_KEEPALIVE_SECONDS=0.01)
    async def test_keep_alive_when_quiet(self):
        tab = await self.open(self.member)
        assert await tab.next() == ": keep-alive\nevent: ping\ndata: {}"

    @override_settings(REALTIME_STREAM_SECONDS=0.05, REALTIME_STREAM_JITTER_SECONDS=0)
    async def test_closes_by_itself(self):
        tab = await self.open(self.member)
        assert await tab.next() is None

    @override_settings(REALTIME_QUEUE_SIZE=3)
    async def test_a_browser_that_falls_behind_is_disconnected(self):
        tab = await self.open(self.member)
        sender = only_stream().task = mock.Mock()
        for n in range(5):
            await self.run_committed(publish, user_channel(self.member.pk), "x", {"n": n})
        await asyncio.sleep(0.05)
        sender.cancel.assert_called_once_with()
        assert await tab.next() is None

    async def test_malformed_events_are_ignored(self):
        tab = await self.open(self.member)
        self.broker.publish(user_channel(self.member.pk), "not json")
        await self.run_committed(publish, user_channel(self.member.pk), "x", {})
        assert await tab.next() == ("x", {})

    async def test_member_of_no_clan(self):
        user = await sync_to_async(UserFactory)()
        tab = await self.open(user)
        await self.run_committed(publish, clan_channel(self.clan.pk), "x", {"secret": True})
        await self.run_committed(publish_now, user_channel(user.pk), "x", {"mine": True})
        assert await tab.next() == ("x", {"mine": True})


def test_replacing_a_stream_never_touches_the_database(monkeypatch):
    """No `django_db` mark, so any query fails: a pool thread would keep its connection."""
    broker = FakeBroker()
    monkeypatch.setattr(shard_store, "get_client", lambda: broker)
    for n in range(4):
        registry.register(1, f"stream-{n}")
    assert [channel for channel, _ in broker.published] == [user_channel(1)]


def test_clans_and_streams_agree_on_who_is_in(db):
    """The stream reads the same membership rows that the clan endpoints check."""
    clan = make_clan()
    user = add_user(clan)
    assert views._clan_id_and_disconnect(user.pk) == clan.pk
    Clan.objects.get(pk=clan.pk).memberships.filter(user=user).delete()
    assert views._clan_id_and_disconnect(user.pk) is None
