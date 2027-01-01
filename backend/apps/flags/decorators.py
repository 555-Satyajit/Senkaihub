from collections.abc import Callable
from functools import wraps
from typing import Any

from apps.flags.services import is_feature_enabled
from common.errors import RuleViolation


def check_feature(key: str) -> None:
    """Refuse when the flag is off. For rules that depend on the request, not on the endpoint."""
    if not is_feature_enabled(key):
        raise RuleViolation(
            code="FEATURE_DISABLED",
            message=f"Feature '{key}' is currently disabled.",
        )


def require_feature(key: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator for Django Ninja endpoints that blocks access when a flag is disabled."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            check_feature(key)
            return func(*args, **kwargs)

        return wrapper

    return decorator
