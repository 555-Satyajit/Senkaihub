import logging

from django.core.cache import cache

from apps.flags.models import FeatureFlag

logger = logging.getLogger(__name__)

FLAGS_CACHE_KEY = "flags:all"
FLAGS_CACHE_TTL = 300


def get_all_flags() -> dict[str, bool]:
    """Return a mapping of all feature flag keys to their effective enabled state.

    Read from the database while the cache is down: nearly every endpoint asks for a flag.
    """
    try:
        cached = cache.get(FLAGS_CACHE_KEY)
    except Exception:
        logger.warning("Read the feature flags from the database: the cache is down")
        cached = None
    if isinstance(cached, dict):
        return cached

    flags = FeatureFlag.objects.select_related("parent").all()
    result = {flag.key: flag.effective_enabled for flag in flags}
    try:
        cache.set(FLAGS_CACHE_KEY, result, timeout=FLAGS_CACHE_TTL)
    except Exception:
        logger.warning("Could not cache the feature flags")
    return result


def is_feature_enabled(key: str) -> bool:
    """Return True if the given feature flag is enabled (defaults to True if unseeded)."""
    return get_all_flags().get(key, True)


def invalidate_flags_cache() -> None:
    """Clear the cached feature flags map."""
    cache.delete(FLAGS_CACHE_KEY)
