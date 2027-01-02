"""GET /api/realtime/stream: one open response per browser tab that events are written to.

A plain async view, because Ninja has no streaming responses. It needs an ASGI server: under
`runserver` Django would collect the endless stream before sending any of it.
"""

import asyncio

from asgiref.sync import sync_to_async
from django.contrib.auth import HASH_SESSION_KEY, get_user_model
from django.db import connections
from django.http import JsonResponse, StreamingHttpResponse
from django.utils.crypto import constant_time_compare
from django.views.decorators.http import require_GET

from apps.clans.models import ClanMembership
from apps.realtime.hub import Hub, RealtimeUnavailable, Stream, get_hub
from apps.realtime.publisher import clan_channel, user_channel
from apps.users.models import User
from common.errors import ErrorOut


class EventStream:
    """The response body. A class, because Django always calls close() on one: a generator that
    was never started would skip its `finally`."""

    def __init__(self, hub: Hub, stream: Stream):
        self._hub = hub
        self._stream = stream

    def __aiter__(self):
        return self

    async def __anext__(self) -> bytes:
        if self._stream.task is None:
            self._stream.task = asyncio.current_task()
            return b": connected\n\n"  # sends the headers, so that the browser sees it open
        chunk = await self._stream.next_chunk()
        if chunk is None:
            raise StopAsyncIteration
        return chunk

    def close(self) -> None:
        # Django calls this in a worker thread.
        self._hub.loop.call_soon_threadsafe(self._hub.close, self._stream)


def _error(code: str, message: str, status: int) -> JsonResponse:
    return JsonResponse(ErrorOut(code=code, message=message).model_dump(), status=status)


def _not_authenticated() -> JsonResponse:
    return _error("not_authenticated", "Sign in first.", 401)


def _signed_in_user(request) -> User | None:
    return request.user if request.user.is_authenticated else None


def _is_still_signed_in(user_id: int, session) -> bool:
    user = get_user_model().objects.filter(pk=user_id, is_active=True).first()
    return (
        user is not None
        and session.exists(session.session_key)
        # Differs once they were signed out everywhere.
        and constant_time_compare(session.get(HASH_SESSION_KEY, ""), user.get_session_auth_hash())
    )


def _clan_id_and_disconnect(user_id: int) -> int | None:
    """The last query. Django would keep the connection until the response ends."""
    try:
        memberships = ClanMembership.objects.filter(user_id=user_id)
        return memberships.values_list("clan_id", flat=True).first()
    finally:
        connections.close_all()


class _SignedOut(Exception):
    pass


async def _subscribe(hub: Hub, stream: Stream, session) -> None:
    # The user's channel first. Somebody kicked or signed out after this gets an access_changed on
    # it; the other way round, a kick in between would leave the stream on the clan's channel.
    await hub.subscribe(stream, user_channel(stream.user_id))
    if not await sync_to_async(_is_still_signed_in)(stream.user_id, session):
        raise _SignedOut
    clan_id = await sync_to_async(_clan_id_and_disconnect)(stream.user_id)
    if clan_id is not None:
        await hub.subscribe(stream, clan_channel(clan_id))


@require_GET
async def stream_view(request):
    hub = get_hub()
    async with hub.opening:
        user = await sync_to_async(_signed_in_user)(request)
        if user is None:
            return _not_authenticated()
        if user.needs_onboarding:
            return _error("onboarding_required", "Finish setting up your account first.", 403)
        stream = hub.open(user.pk)
        try:
            await _subscribe(hub, stream, request.session)
        except _SignedOut:
            hub.close(stream)
            return _not_authenticated()
        except RealtimeUnavailable:
            hub.close(stream)
            return _error("service_unavailable", "Live updates are unavailable.", 503)
        except BaseException:  # the browser left, too
            hub.close(stream)
            raise
    try:
        await hub.register(stream)
    except BaseException:
        hub.close(stream)
        raise
    return StreamingHttpResponse(
        EventStream(hub, stream),
        content_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
