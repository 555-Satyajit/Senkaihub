import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def _clear_cache():
    # Profiles are cached by username; the DB rolls back between tests but the cache does not.
    cache.clear()
    yield
    cache.clear()
