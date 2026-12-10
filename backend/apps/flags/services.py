from django.core.cache import cache

from apps.flags.models import FeatureFlag

FLAGS_CACHE_KEY = "flags:all"
FLAGS_CACHE_TTL = 300


def get_all_flags() -> dict[str, bool]:
    """Return a mapping of all feature flag keys to their effective enabled state."""
    cached = cache.get(FLAGS_CACHE_KEY)
    if isinstance(cached, dict):
        return cached

    flags = FeatureFlag.objects.select_related("parent").all()
    result = {flag.key: flag.effective_enabled for flag in flags}
    cache.set(FLAGS_CACHE_KEY, result, timeout=FLAGS_CACHE_TTL)
    return result


def is_feature_enabled(key: str) -> bool:
    """Return True if the given feature flag is enabled (defaults to True if unseeded)."""
    return get_all_flags().get(key, True)


def invalidate_flags_cache() -> None:
    """Clear the cached feature flags map."""
    cache.delete(FLAGS_CACHE_KEY)
