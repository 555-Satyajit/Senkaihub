"""Checks for links users give us as evidence or credit (post sources, reports)."""

import unicodedata
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

from common.errors import RuleViolation

MAX_EXTERNAL_URL_LENGTH = 500
_validate_url = URLValidator(schemes=["http", "https"])


def _host(url: str) -> str:
    # NFKC folds lookalikes browsers resolve to ASCII (e.g. fullwidth letters) before comparing.
    host = unicodedata.normalize("NFKC", urlsplit(url).hostname or "")
    return host.rstrip(".").lower()


def validate_external_url(url: str, *, status: int) -> None:
    """Raise `invalid_source_url` unless url is a public http(s) URL that isn't on our own hosts."""

    def invalid(message: str) -> RuleViolation:
        return RuleViolation("invalid_source_url", message, status=status)

    if len(url) > MAX_EXTERNAL_URL_LENGTH:
        raise invalid(f"Source link must be {MAX_EXTERNAL_URL_LENGTH} characters or fewer.")
    try:
        _validate_url(url)
    except ValidationError as exc:
        raise invalid("Source link must be a public http(s) URL.") from exc
    parts = urlsplit(url)
    # "https://pixiv.net@evil.example" would show one host and link to another.
    if parts.username is not None or parts.password is not None:
        raise invalid("Source link must be a public http(s) URL.")
    host = _host(url)
    own_hosts = {h for h in (_host(settings.FRONTEND_URL), _host(settings.R2_PUBLIC_BASE_URL)) if h}
    if any(host == own or host.endswith(f".{own}") for own in own_hosts):
        raise invalid("Source link must point to the original, not to SenkaiHub.")
