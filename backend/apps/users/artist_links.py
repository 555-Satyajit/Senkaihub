"""Turns an art profile URL into a platform and a normalized handle. The URL is never fetched.

One account must always give one handle, because "one verified user per handle" compares them.
So an X, Pixiv or Bluesky URL we can't read is refused instead of being stored as "other".
"""

import re
from typing import NamedTuple
from urllib.parse import urlsplit

from apps.users.models import ArtistLink
from common.errors import RuleViolation

MAX_URL_LENGTH = 250

Platform = ArtistLink.Platform

_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
# At least one dot and a non-numeric last label, so no localhost and no IP addresses.
_DOMAIN_RE = re.compile(rf"(?:{_LABEL}\.)+(?:[a-z]{{2,63}}|xn--[a-z0-9-]{{1,59}})")
_PRINTABLE_ASCII_RE = re.compile(r"[!-~]+")
_X_PATH_RE = re.compile(r"/([a-z0-9_]{1,15})/?")
_PIXIV_PATH_RE = re.compile(r"/(?:[a-z]{2}/)?users/0*([1-9][0-9]{0,14})/?")
_BLUESKY_PATH_RE = re.compile(r"/profile/([a-z0-9.-]{1,253})/?")
_OTHER_PATH_RE = re.compile(r"(?:/[A-Za-z0-9_.~@+-]+)*/?")

_HOSTS = {
    "x.com": Platform.X,
    "www.x.com": Platform.X,
    "mobile.x.com": Platform.X,
    "twitter.com": Platform.X,
    "www.twitter.com": Platform.X,
    "mobile.twitter.com": Platform.X,
    "pixiv.net": Platform.PIXIV,
    "www.pixiv.net": Platform.PIXIV,
    "bsky.app": Platform.BLUESKY,
    "www.bsky.app": Platform.BLUESKY,
}
# These domains, subdomains included, lead to accounts on the platforms above.
_PLATFORM_DOMAINS = ("x.com", "twitter.com", "pixiv.net", "pixiv.me", "bsky.app", "bsky.social")
# x.com pages that look like handles.
_X_PAGES = frozenset(
    {"compose", "explore", "hashtag", "home", "i", "intent", "jobs", "login", "logout",
     "messages", "notifications", "privacy", "search", "settings", "share", "signup", "tos"}
)  # fmt: skip


class ParsedProfile(NamedTuple):
    platform: str
    handle: str
    profile_url: str


def _invalid(message: str) -> RuleViolation:
    return RuleViolation("invalid_profile_url", message)


def _split(url: str) -> tuple[str, str, bool]:
    """(host, path, whether a query or fragment follows) of a plain http(s) URL."""
    # urlsplit silently drops tabs and newlines, and browsers read "\" as "/".
    if len(url) > MAX_URL_LENGTH or not _PRINTABLE_ASCII_RE.fullmatch(url) or "\\" in url:
        raise _invalid("Enter a valid profile link.")
    try:
        parts = urlsplit(url)
        host, port = (parts.hostname or "").removesuffix("."), parts.port
    except ValueError:
        raise _invalid("Enter a valid profile link.") from None
    if parts.scheme not in ("http", "https"):
        raise _invalid("The link must start with https://.")
    if "@" in parts.netloc or port is not None or not _DOMAIN_RE.fullmatch(host):
        raise _invalid("Enter a valid profile link.")
    return host, parts.path, bool(parts.query or parts.fragment)


def parse_profile_url(url: str) -> ParsedProfile:
    """Parse and normalize a profile URL, or raise RuleViolation("invalid_profile_url")."""
    host, path, has_suffix = _split(url.strip())
    platform = _HOSTS.get(host)

    if platform == Platform.X:
        match = _X_PATH_RE.fullmatch(path.lower())
        if not match or match[1] in _X_PAGES:
            raise _invalid("Use your X profile link, like https://x.com/yourname.")
        return ParsedProfile(platform, match[1], f"https://x.com/{match[1]}")

    if platform == Platform.PIXIV:
        match = _PIXIV_PATH_RE.fullmatch(path)
        if not match:
            raise _invalid("Use your Pixiv profile link, like https://www.pixiv.net/users/12345.")
        return ParsedProfile(platform, match[1], f"https://www.pixiv.net/users/{match[1]}")

    if platform == Platform.BLUESKY:
        # A did: link is the same account under another name, so only the handle form is accepted.
        match = _BLUESKY_PATH_RE.fullmatch(path.lower())
        if not match or not _DOMAIN_RE.fullmatch(match[1]):
            raise _invalid(
                "Use your Bluesky profile link, like https://bsky.app/profile/you.bsky.social."
            )
        return ParsedProfile(platform, match[1], f"https://bsky.app/profile/{match[1]}")

    if any(host == domain or host.endswith(f".{domain}") for domain in _PLATFORM_DOMAINS):
        raise _invalid("Use the main x.com, pixiv.net or bsky.app link to your profile.")

    # Unknown sites may be case-sensitive or tell profiles apart by query or fragment: don't guess.
    segments = path.split("/")
    if has_suffix or not _OTHER_PATH_RE.fullmatch(path) or "." in segments or ".." in segments:
        raise _invalid("Use the plain link to your profile page, without anything after a ? or #.")
    handle = f"{host.removeprefix('www.')}{path.rstrip('/')}"
    return ParsedProfile(Platform.OTHER, handle, f"https://{host}{path.rstrip('/')}")
