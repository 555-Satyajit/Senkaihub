"""Which streams each person has open, across all workers. Kept in Valkey, always with a TTL."""

import logging
import time

from django.conf import settings

from apps.posts import shard_store
from apps.realtime.publisher import REPLACED, publish_now, user_channel

logger = logging.getLogger(__name__)


def _key(user_id: int) -> str:
    return f"rt:streams:{user_id}"


def _max_age() -> int:
    """Longer than any stream lives, so a crashed worker's entries go by themselves."""
    return settings.REALTIME_STREAM_SECONDS + settings.REALTIME_STREAM_JITTER_SECONDS + 60


def register(user_id: int, stream_id: str) -> None:
    """Count a new stream, and close the person's oldest ones beyond the limit. Never raises."""
    try:
        client = shard_store.get_client()
        if client is None:
            return
        key, now = _key(user_id), time.time()
        pipe = client.pipeline()
        pipe.zremrangebyscore(key, 0, now - _max_age())
        pipe.zadd(key, {stream_id: now})
        pipe.expire(key, _max_age())
        pipe.zrange(key, 0, -settings.REALTIME_MAX_STREAMS_PER_USER - 1)
        extra = [member.decode() for member in pipe.execute()[-1]]
        if extra:
            client.zrem(key, *extra)
        for old in extra:
            publish_now(user_channel(user_id), REPLACED, {"stream": old})
    except Exception:
        logger.warning("Could not count a stream", exc_info=True)


def forget(user_id: int, stream_id: str) -> None:
    """The stream is closed. Never raises."""
    try:
        client = shard_store.get_client()
        if client is not None:
            client.zrem(_key(user_id), stream_id)
    except Exception:
        logger.warning("Could not uncount a stream", exc_info=True)
