"""Reads anime, manga, manhwa, and manhua pages from the public Kitsu JSON:API."""

import re
import time
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlparse

import httpx

from apps.tracker.models import TITLE_MAX, SeriesKind, SeriesRelation, SeriesStatus

API_BASE = "https://kitsu.io/api/edge"
HEADERS = {
    "Accept": "application/vnd.api+json",
    "User-Agent": "SenkaiHub-Chronicles/1.0",
}
PAGE_LIMIT = 20
TIMEOUT_SECONDS = 30
ATTEMPTS = 4
PACE_SECONDS = 0.35
MAX_IMAGE_BYTES = 10 * 1024 * 1024

# Only fetch images from Kitsu's known media hosts.
ALLOWED_IMAGE_HOSTS = frozenset({"media.kitsu.io", "media.kitsu.app"})

STATUS_MAP = {
    "current": SeriesStatus.AIRING,
    "upcoming": SeriesStatus.UPCOMING,
    "tba": SeriesStatus.UPCOMING,
    "unreleased": SeriesStatus.UPCOMING,
    "finished": SeriesStatus.FINISHED,
}

ROLE_MAP = {
    "sequel": SeriesRelation.Role.SEQUEL,
    "prequel": SeriesRelation.Role.PREQUEL,
    "adaptation": SeriesRelation.Role.ADAPTATION,
    "side_story": SeriesRelation.Role.SIDE_STORY,
    "spinoff": SeriesRelation.Role.SPINOFF,
}


@dataclass(frozen=True)
class KitsuRelation:
    role: str
    target_media_type: str  # "anime" or "manga" (Kitsu API type)
    target_kitsu_id: str


class KitsuError(Exception):
    """Kitsu failed to return a usable response after retries."""


@dataclass(frozen=True)
class KitsuEntry:
    kitsu_id: str
    kind: str
    title: str
    title_native: str
    subtype: str
    status: str
    synopsis: str
    genres: tuple[str, ...]
    start_date: date | None
    popularity_rank: int | None
    total_units: int | None
    youtube_trailer_id: str
    poster_source_url: str
    banner_source_url: str
    relations: tuple[KitsuRelation, ...] = ()


def _parse_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


SOURCE_TAG_RE = re.compile(
    r"(?:\s*(?:\(Source:[^)]*\)|\[Written by[^\]]*\]|\(Adapted from[^)]*\)))+\s*$",
    re.IGNORECASE,
)


def _clean_synopsis(raw: str | None) -> str:
    text = (raw or "").replace("\x00", "").strip()
    return SOURCE_TAG_RE.sub("", text).strip()[:4000]


def _clean_text(value: str | None, *, limit: int | None = None) -> str:
    cleaned = " ".join((value or "").replace("\x00", "").split()).strip()
    return cleaned[:limit] if limit else cleaned


def _pick_image(block: dict | None, keys: tuple[str, ...]) -> str:
    if not isinstance(block, dict):
        return ""
    for key in keys:
        url = block.get(key)
        if isinstance(url, str) and url.startswith("https://"):
            host = (urlparse(url).hostname or "").lower()
            if host in ALLOWED_IMAGE_HOSTS:
                return url
    return ""


def _parse_entry(
    item: dict,
    kind: str,
    categories: dict[str, str],
    media_rels: dict[str, KitsuRelation],
) -> KitsuEntry | None:
    attrs = item.get("attributes") or {}
    titles = attrs.get("titles") or {}
    title = _clean_text(
        titles.get("en")
        or titles.get("en_us")
        or attrs.get("canonicalTitle")
        or titles.get("en_jp"),
        limit=TITLE_MAX,
    )
    if not title:
        return None
    native = _clean_text(titles.get("ja_jp") or titles.get("ko_kr") or "", limit=TITLE_MAX)
    raw_units = attrs.get("episodeCount") if kind == SeriesKind.ANIME else attrs.get("chapterCount")
    total_units = raw_units if isinstance(raw_units, int) and 0 < raw_units <= 10_000 else None
    rank = attrs.get("popularityRank")
    popularity_rank = rank if isinstance(rank, int) and rank > 0 else None

    rel_cats = ((item.get("relationships") or {}).get("categories") or {}).get("data") or []
    genres = tuple(
        sorted(
            {
                categories[c["id"]]
                for c in rel_cats
                if isinstance(c, dict) and c.get("id") in categories
            }
        )
    )
    raw_rels = ((item.get("relationships") or {}).get("mediaRelationships") or {}).get("data") or []
    relations = tuple(
        media_rels[str(r["id"])]
        for r in raw_rels
        if isinstance(r, dict) and str(r.get("id")) in media_rels
    )

    return KitsuEntry(
        kitsu_id=str(item.get("id", "")),
        kind=kind,
        title=title,
        title_native=native,
        subtype=_clean_text(attrs.get("subtype"), limit=20).lower(),
        status=STATUS_MAP.get(str(attrs.get("status") or "").lower(), SeriesStatus.UNKNOWN),
        synopsis=_clean_synopsis(attrs.get("synopsis")),
        genres=genres[:12],
        start_date=_parse_date(attrs.get("startDate")),
        popularity_rank=popularity_rank,
        total_units=total_units,
        youtube_trailer_id=_clean_text(attrs.get("youtubeVideoId"), limit=32),
        poster_source_url=_pick_image(
            attrs.get("posterImage"), ("medium", "large", "small", "original")
        ),
        banner_source_url=_pick_image(attrs.get("coverImage"), ("large", "small", "original")),
        relations=relations,
    )


def _request_with_retry(
    client: httpx.Client, url: str, params: dict | None = None
) -> httpx.Response:
    problem = ""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            response = client.get(url, params=params)
        except httpx.HTTPError as exc:
            problem = type(exc).__name__
        else:
            if response.status_code == 200:
                return response
            problem = f"HTTP {response.status_code}"
            if response.status_code != 429 and response.status_code < 500:
                break
            retry_after = response.headers.get("Retry-After", "")
            wait = min(int(retry_after) if retry_after.isdecimal() else 2**attempt, 30)
            if attempt < ATTEMPTS:
                time.sleep(wait)
                continue
        if attempt < ATTEMPTS:
            time.sleep(min(2**attempt, 20))
    raise KitsuError(f"Kitsu request failed ({problem}).")


def _parse_media_rels(included: list[dict]) -> dict[str, KitsuRelation]:
    rels: dict[str, KitsuRelation] = {}
    for inc in included:
        if inc.get("type") != "mediaRelationships" or not inc.get("id"):
            continue
        role = ROLE_MAP.get(str((inc.get("attributes") or {}).get("role") or "").lower())
        dest = ((inc.get("relationships") or {}).get("destination") or {}).get("data")
        if not role or not isinstance(dest, dict) or not dest.get("id") or not dest.get("type"):
            continue
        rels[str(inc["id"])] = KitsuRelation(
            role=role,
            target_media_type=str(dest["type"]),
            target_kitsu_id=str(dest["id"]),
        )
    return rels


def fetch_page(
    client: httpx.Client, *, kind: str, offset: int, limit: int = PAGE_LIMIT
) -> list[KitsuEntry]:
    """Fetch one popularity-ordered page of Anime, Manga, Manhwa, or Manhua from Kitsu."""
    endpoint = f"{API_BASE}/anime" if kind == SeriesKind.ANIME else f"{API_BASE}/manga"
    params: dict[str, str | int] = {
        "page[limit]": min(limit, PAGE_LIMIT),
        "page[offset]": offset,
        "sort": "popularityRank",
        "include": "categories,mediaRelationships.destination",
    }
    if kind != SeriesKind.ANIME:
        params["filter[subtype]"] = kind
    payload = _request_with_retry(client, endpoint, params=params).json()
    included = payload.get("included") or []
    categories = {
        str(inc["id"]): _clean_text((inc.get("attributes") or {}).get("title"), limit=40)
        for inc in included
        if inc.get("type") == "categories" and inc.get("id")
    }
    media_rels = _parse_media_rels(included)
    entries: list[KitsuEntry] = []
    for raw in payload.get("data") or []:
        entry = _parse_entry(raw, kind, categories, media_rels)
        if entry is not None and entry.kitsu_id:
            entries.append(entry)
    return entries


def download_image(client: httpx.Client, url: str) -> bytes | None:
    """Download one Kitsu image within MAX_IMAGE_BYTES; returns None on failure."""
    host = (urlparse(url).hostname or "").lower()
    if not url.startswith("https://") or host not in ALLOWED_IMAGE_HOSTS:
        return None
    try:
        with client.stream("GET", url, follow_redirects=False) as response:
            if response.status_code != 200:
                return None
            chunks: list[bytes] = []
            total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > MAX_IMAGE_BYTES:
                    return None
                chunks.append(chunk)
            return b"".join(chunks)
    except httpx.HTTPError:
        return None


def is_playable_youtube_trailer(client: httpx.Client, video_id: str) -> bool:
    """Return True only if YouTube oEmbed confirms the video is public and embeddable."""
    if not video_id:
        return False
    try:
        response = client.get(
            "https://www.youtube.com/oembed",
            params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
            timeout=10,
        )
        return response.status_code == 200
    except httpx.HTTPError:
        return False


def make_client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_SECONDS, headers=HEADERS)
