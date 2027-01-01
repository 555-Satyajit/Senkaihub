"""Sending an event to the open streams of a person or a clan.

Events only announce changes. PostgreSQL stays the source of truth, so a lost event costs a delay
and never any data. Any app may publish, so this module knows none of them.
"""

import json
import logging
from collections.abc import Iterable

from django.db import transaction

from apps.posts import shard_store

logger = logging.getLogger(__name__)

# Closes the person's streams: their clan changed, so each stream needs other channels, or they
# signed out or were deactivated.
ACCESS_CHANGED = "access_changed"
# Closes one stream, because the same person opened too many.
REPLACED = "replaced"


def user_channel(user_id: int) -> str:
    return f"rt:user:{user_id}"


def clan_channel(clan_id: int) -> str:
    return f"rt:clan:{clan_id}"


def publish(channel: str, type: str, payload: dict) -> None:
    """Send an event to everyone on the channel, once the current transaction commits."""
    publish_many([channel], type, payload)


def publish_many(channels: Iterable[str], type: str, payload: dict) -> None:
    """publish, for the same event on several channels. Never raises."""
    try:
        channels = list(channels)
        message = _message(type, payload)
        transaction.on_commit(lambda: _send(channels, message))
    except Exception:
        logger.exception("Could not publish %s", type)


def publish_now(channel: str, type: str, payload: dict) -> None:
    """publish, for what no transaction has to commit first.

    on_commit connects to the database even outside a transaction, and a thread of the event
    stream would keep that connection.
    """
    _send([channel], _message(type, payload))


def _message(type: str, payload: dict) -> str:
    return json.dumps({"type": type, "data": payload})


def publish_access_changed(user_ids: Iterable[int]) -> None:
    """What these people may receive changed. Call it before publishing anything else about it."""
    publish_many([user_channel(pk) for pk in user_ids], ACCESS_CHANGED, {})


def _send(channels: list[str], message: str) -> None:
    try:
        client = shard_store.get_client()
        if client is None or not channels:  # no Valkey in tests, unless they ask for the fake
            return
        pipe = client.pipeline()
        for channel in channels:
            pipe.publish(channel, message)
        pipe.execute()
    except Exception:
        logger.warning("Could not publish to %s channel(s)", len(channels), exc_info=True)
