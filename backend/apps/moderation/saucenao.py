"""Looks a Hall of Fame finalist's image up on SauceNAO, to catch art stolen from other sites.

The API key travels in the query string, so nothing here may log a URL or an httpx exception
(its text contains the URL). settings.LOGGING keeps httpx's own request log quiet as well.
"""

import contextlib
import logging
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx
from django.conf import settings
from django.core.cache import cache
from django.db import transaction

from apps.posts.models import HallOfFameEntry, Post
from apps.posts.services import hold_post
from apps.users.artist_links import parse_profile_url
from apps.users.models import ArtistLink
from common.errors import RuleViolation

from .models import IntegritySignal
from .services import record_signal

logger = logging.getLogger(__name__)

SEARCH_URL = "https://saucenao.com/search.php"
TIMEOUT_SECONDS = 20
MAX_RESULTS = 5
REVERSE_IMAGE_HOLD_REASON = "reverse_image_match"
DEDUPE_KEY = "saucenao"

BUDGET_KEY = "integrity:saucenao:budget"
BUDGET_TTL = 24 * 60 * 60
SLOT_KEY = "integrity:saucenao:slot"
# One search covers a post in every scope and period it is a finalist in.
CHECKED_TTL = 30 * 24 * 60 * 60
# After a failure the hourly run tries again, but not more often than this.
FAILED_TTL = 6 * 60 * 60

Account = tuple[str, str]  # (ArtistLink.Platform, normalized handle)


class RateLimited(Exception):
    """SauceNAO asked us to slow down, or another search just ran; try again later."""


class SearchFailed(Exception):
    """No usable answer. The message is safe to log."""


@dataclass(frozen=True)
class Match:
    similarity: float
    accounts: frozenset[Account]  # who posted or made it, as far as the result says
    creators: frozenset[str]  # plain names, lower case; repost sites give nothing better
    urls: tuple[str, ...]


def _client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_SECONDS)


def _checked_key(post_id: int) -> str:
    return f"integrity:saucenao:post:{post_id}"


def was_checked(post_id: int) -> bool:
    return cache.get(_checked_key(post_id)) is not None


def _spend_budget() -> bool:
    """Count one search against the 24-hour budget; False once it is used up."""
    if cache.add(BUDGET_KEY, 1, timeout=BUDGET_TTL):
        return settings.SAUCENAO_DAILY_LIMIT >= 1
    try:
        return cache.incr(BUDGET_KEY) <= settings.SAUCENAO_DAILY_LIMIT
    except ValueError:  # expired between add() and incr()
        return cache.add(BUDGET_KEY, 1, timeout=BUDGET_TTL)


def _refund_budget() -> None:
    """Give back a search that SauceNAO refused to run."""
    with contextlib.suppress(ValueError):  # expired meanwhile
        cache.decr(BUDGET_KEY)


def _take_slot() -> bool:
    """Keep searches SAUCENAO_MIN_INTERVAL_SECONDS apart, whichever run queued them."""
    interval = settings.SAUCENAO_MIN_INTERVAL_SECONDS
    return interval <= 0 or cache.add(SLOT_KEY, 1, timeout=interval)


def _account(url) -> Account | None:
    """The X, Pixiv or Bluesky account a link belongs to, also for links to a single post."""
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url.strip())
        host = (parts.hostname or "").removeprefix("www.").removeprefix("mobile.")
    except ValueError:
        return None
    segments = [segment for segment in parts.path.split("/") if segment]
    if host in ("x.com", "twitter.com") and segments:
        url = f"https://x.com/{segments[0]}"
    elif host == "bsky.app" and len(segments) >= 2:
        url = f"https://bsky.app/profile/{segments[1]}"
    elif host != "pixiv.net":
        return None
    try:
        profile = parse_profile_url(url)
    except RuleViolation:
        return None
    return profile.platform, profile.handle


def _profile(url) -> Account | None:
    """Like _account, but for a link known to be a profile, so any site counts."""
    if account := _account(url):
        return account
    try:
        profile = parse_profile_url(url) if isinstance(url, str) else None
    except RuleViolation:
        return None
    return (profile.platform, profile.handle) if profile else None


def _names(value) -> set[str]:
    values = value if isinstance(value, list) else [value]
    return {name.strip().lower() for name in values if isinstance(name, str) and name.strip()}


def _match(result: dict) -> Match:
    data = result["data"]
    urls = [url for url in data.get("ext_urls") or [] if isinstance(url, str)]
    accounts = {_account(url) for url in (*urls, data.get("source"))}
    accounts.add(_profile(data.get("author_url")))
    if data.get("member_id") and any("pixiv.net" in url for url in urls):
        accounts.add((ArtistLink.Platform.PIXIV, str(data["member_id"])))
    if handle := data.get("twitter_user_handle"):
        accounts.add((ArtistLink.Platform.X, str(handle).lower()))
    creators = _names(data.get("creator")) | _names(data.get("author_name"))
    return Match(
        similarity=float(result["header"]["similarity"]),
        accounts=frozenset(accounts - {None}),
        creators=frozenset(creators),
        urls=tuple(urls[:3]),
    )


def _search(image_url: str) -> list[Match]:
    """Matches at or above SAUCENAO_MIN_SIMILARITY, best first."""
    params = {
        "output_type": 2,
        "numres": MAX_RESULTS,
        "api_key": settings.SAUCENAO_API_KEY,
        "url": image_url,
    }
    try:
        with _client() as client:
            response = client.get(SEARCH_URL, params=params)
    except httpx.HTTPError as exc:
        raise SearchFailed(type(exc).__name__) from None
    if response.status_code == 429:
        raise RateLimited
    if response.status_code != 200:
        raise SearchFailed(f"HTTP {response.status_code}")
    try:
        body = response.json()
        header = body["header"]
        results = body.get("results") or []
        if not results and int(header.get("status", 0)) != 0:
            raise SearchFailed(f"status {int(header['status'])}")
        matches = [_match(result) for result in results]
        remaining = int(header.get("long_remaining", 1))
    except (AttributeError, KeyError, TypeError, ValueError):
        raise SearchFailed("unexpected answer") from None
    if remaining <= 0:
        # Their count is the one that matters, e.g. when the key is also used by hand.
        cache.set(BUDGET_KEY, settings.SAUCENAO_DAILY_LIMIT, timeout=FAILED_TTL)
    strong = [m for m in matches if m.similarity >= settings.SAUCENAO_MIN_SIMILARITY]
    return sorted(strong, key=lambda match: -match.similarity)


def judge(matches: list[Match], own: set[Account]) -> tuple[str, list[Match]]:
    """("", []) for no concern, else (severity, the matches behind it).

    Repost sites such as Danbooru show art under the uploader's own words, and the artist may be
    our author. So a match without a known account is only worth a look (MEDIUM), and none at all
    once another match leads to the author. HIGH, which also holds the post, needs an account that
    isn't the author's, with nothing pointing to the author.
    """
    own_names = {handle.lower() for _, handle in own}
    mine, others, unknown = [], [], []
    for match in matches:
        if match.accounts & own or (not match.accounts and match.creators & own_names):
            mine.append(match)
        elif match.accounts:
            others.append(match)
        else:
            unknown.append(match)
    if others:
        severity = IntegritySignal.Severity.MEDIUM if mine else IntegritySignal.Severity.HIGH
        return severity, others
    if unknown and not mine:
        return IntegritySignal.Severity.MEDIUM, unknown
    return "", []


def _record(post_id: int, severity: str, matches: list[Match], *, has_links: bool) -> None:
    best = matches[0]
    details = {
        "similarity": best.similarity,
        "account": ", ".join(sorted(f"{site}:{name}" for site, name in best.accounts)) or "unknown",
        "url": best.urls[0] if best.urls else "",
        # Without one, the matched account may well be the author's own.
        "author_has_verified_links": has_links,
        "matches": [
            {"similarity": match.similarity, "urls": list(match.urls)} for match in matches
        ],
    }
    with transaction.atomic():
        # The post first, then its signals: the same lock order as decide_post.
        post = Post.objects.select_for_update().filter(pk=post_id).first()
        kind = IntegritySignal.Kind.REVERSE_IMAGE_MATCH
        if (
            post is None
            or IntegritySignal.objects.filter(post=post, kind=kind, dedupe_key=DEDUPE_KEY).exists()
        ):
            return  # recorded before; an admin may have dismissed it
        record_signal(
            kind=kind,
            severity=severity,
            post=post,
            subject_user=post.author,
            details=details,
            dedupe_key=DEDUPE_KEY,
        )
        if severity == IntegritySignal.Severity.HIGH:
            hold_post(post, REVERSE_IMAGE_HOLD_REASON)


def _finalist(post_id: int) -> Post | None:
    """The post, if it is still in review and may be shown to an outside service."""
    in_review = HallOfFameEntry.objects.filter(status=HallOfFameEntry.Status.PROVISIONAL)
    return (
        Post.objects.filter(
            pk=post_id,
            pk__in=in_review.values("post_id"),
            author__is_private=False,
            author__is_active=True,
        )
        .exclude(image_url="")
        .exclude(apex_status=Post.ApexStatus.EXCLUDED)
        .first()
    )


def check_reverse_image(post_id: int) -> None:
    """Search a finalist's image once and record what it finds.

    Raises RateLimited, for the task to retry. Any other failure is logged and holds nothing.
    """
    if not settings.SAUCENAO_API_KEY:
        return
    post = _finalist(post_id)
    if post is None:
        return
    # Taken before searching, so two runs can't both spend budget on this post. Only a finished
    # search keeps it for long: a crash or an error is tried again within the review window.
    if not cache.add(_checked_key(post_id), 1, timeout=FAILED_TTL):
        return
    try:
        if not _take_slot():
            raise RateLimited
        if not _spend_budget():
            logger.warning("SauceNAO budget used up; post %s is not checked", post_id)
            cache.delete(_checked_key(post_id))
            return
        try:
            matches = _search(post.image_url)
        except RateLimited:
            _refund_budget()
            raise
    except RateLimited:
        cache.delete(_checked_key(post_id))
        raise
    except SearchFailed as exc:
        logger.warning("SauceNAO search for post %s failed: %s", post_id, exc)
        return
    links = ArtistLink.objects.filter(user=post.author_id, status=ArtistLink.Status.VERIFIED)
    own = set(links.values_list("platform", "handle"))
    severity, evidence = judge(matches, own)
    if evidence:
        _record(post_id, severity, evidence, has_links=bool(own))
    cache.set(_checked_key(post_id), 1, timeout=CHECKED_TTL)
