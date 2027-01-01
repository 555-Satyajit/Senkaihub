"""Reads anime and manga from Wikidata, whose data is public domain (CC0).

First the ids of every item with a MyAnimeList or AniList ID, then the details of a few items at a
time. The service stops a query after 60 seconds and answers with one row per combination of
values, so the detail query groups by item: a row is always a whole item.
"""

import time
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import batched

import httpx

from apps.tracker.models import TITLE_MAX, SeriesExternalId, SeriesKind

ENDPOINT = "https://query.wikidata.org/sparql"
# Generic on purpose: nothing here may identify a person or this project.
HEADERS = {
    "User-Agent": "series-catalogue-import/1.0",
    "Accept": "application/sparql-results+json",
}
TIMEOUT_SECONDS = 70
ITEMS_PER_QUERY = 200
ATTEMPTS = 5
MAX_WAIT_SECONDS = 120
MAX_TOTAL = 10_000  # more "episodes" than this is a mistake

MAL, ANILIST = SeriesExternalId.Provider.MAL, SeriesExternalId.Provider.ANILIST
# The Wikidata property for each site's ID.
ID_PROPERTIES = {
    SeriesKind.ANIME: {MAL: "P4086", ANILIST: "P8729"},
    SeriesKind.MANGA: {MAL: "P4087", ANILIST: "P8731"},
}

IDS_QUERY = "SELECT DISTINCT ?item WHERE {{ ?item wdt:{mal}|wdt:{anilist} [] }}"
# P1113 is the number of episodes.
DETAILS_QUERY = """
SELECT ?item
  (GROUP_CONCAT(DISTINCT ?malId; separator="|") AS ?mal)
  (GROUP_CONCAT(DISTINCT ?anilistId; separator="|") AS ?anilist)
  (GROUP_CONCAT(DISTINCT ?episodes; separator="|") AS ?totals)
  (SAMPLE(?en) AS ?title) (SAMPLE(?ja) AS ?native)
WHERE {{
  VALUES ?item {{ {items} }}
  OPTIONAL {{ ?item wdt:{mal} ?malId }}
  OPTIONAL {{ ?item wdt:{anilist} ?anilistId }}
  OPTIONAL {{ ?item wdt:P1113 ?episodes }}
  OPTIONAL {{ ?item rdfs:label ?en FILTER(LANG(?en) = "en") }}
  OPTIONAL {{ ?item rdfs:label ?ja FILTER(LANG(?ja) = "ja") }}
}} GROUP BY ?item
"""


class WikidataError(Exception):
    """No usable answer, after several attempts."""


@dataclass(frozen=True)
class Item:
    wikidata_id: str
    kind: str
    title: str  # empty without an English label
    title_native: str
    total_units: int | None
    external_ids: tuple[tuple[str, str], ...]  # (provider, id)


def _client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_SECONDS, headers=HEADERS)


def _wait_before(attempt: int, response: httpx.Response | None) -> float:
    asked = response.headers.get("Retry-After", "") if response is not None else ""
    return min(int(asked) if asked.isdecimal() else 2**attempt, MAX_WAIT_SECONDS)


def _query(client: httpx.Client, sparql: str) -> list[dict[str, str]]:
    """The rows as {variable: value}. Waits and tries again when the service is busy."""
    problem = ""
    for attempt in range(1, ATTEMPTS + 1):
        response = None
        try:
            response = client.post(ENDPOINT, data={"query": sparql})
        except httpx.HTTPError as exc:
            problem = type(exc).__name__
        else:
            if response.status_code == 200:
                try:
                    rows = response.json()["results"]["bindings"]
                    return [{name: cell["value"] for name, cell in row.items()} for row in rows]
                except (AttributeError, KeyError, TypeError, ValueError):
                    # It can run out of time after it has started to answer.
                    problem = "an incomplete answer"
            else:
                problem = f"HTTP {response.status_code}"
                if response.status_code != 429 and response.status_code < 500:
                    break
        if attempt < ATTEMPTS:
            time.sleep(_wait_before(attempt, response))
    raise WikidataError(f"Wikidata gave no usable answer ({problem}).")


def _item_id(row: dict[str, str]) -> str:
    return row["item"].rsplit("/", 1)[-1]


def _numbers(joined: str) -> list[int]:
    """The whole numbers in a grouped column, e.g. "12|24"."""
    return sorted({int(value) for value in joined.split("|") if value.isdecimal()})


def _total(kind: str, joined: str) -> int | None:
    """The episode count, if there is exactly one. Wikidata has no property for chapters."""
    if kind != SeriesKind.ANIME:
        return None
    totals = _numbers(joined)
    return totals[0] if len(totals) == 1 and 0 < totals[0] <= MAX_TOTAL else None


def _label(row: dict[str, str], name: str) -> str:
    return " ".join(row.get(name, "").replace("\x00", "").split())[:TITLE_MAX].strip()


def _item(row: dict[str, str], kind: str) -> Item:
    return Item(
        wikidata_id=_item_id(row),
        kind=kind,
        title=_label(row, "title"),
        title_native=_label(row, "native"),
        total_units=_total(kind, row.get("totals", "")),
        external_ids=tuple(
            (provider, str(number))
            for provider in (MAL, ANILIST)
            for number in _numbers(row.get(provider, ""))
        ),
    )


def _ids(client: httpx.Client, kind: str) -> list[str]:
    """Every item of this kind, lowest number first, so that a limited run always takes the
    same ones."""
    rows = _query(client, IDS_QUERY.format(**ID_PROPERTIES[kind]))
    return sorted({_item_id(row) for row in rows}, key=lambda item_id: int(item_id[1:]))


@dataclass(frozen=True)
class Catalogue:
    ids: dict[str, list[str]]  # per kind, without the mixed ones
    mixed: list[str]  # items with both an anime and a manga ID, which can't be one series


def fetch_ids() -> Catalogue:
    with _client() as client:
        found = {kind: _ids(client, kind) for kind in ID_PROPERTIES}
    mixed = set(found[SeriesKind.ANIME]) & set(found[SeriesKind.MANGA])
    return Catalogue(
        ids={kind: [pk for pk in ids if pk not in mixed] for kind, ids in found.items()},
        mixed=[pk for pk in found[SeriesKind.ANIME] if pk in mixed],
    )


def fetch_items(kind: str, ids: list[str]) -> Iterator[list[Item]]:
    """The items' details, a page at a time."""
    with _client() as client:
        for page in batched(ids, ITEMS_PER_QUERY):
            items = " ".join(f"wd:{item_id}" for item_id in page)
            rows = _query(client, DETAILS_QUERY.format(items=items, **ID_PROPERTIES[kind]))
            yield [_item(row, kind) for row in rows]
