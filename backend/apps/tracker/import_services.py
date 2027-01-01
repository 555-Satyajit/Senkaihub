"""Importing progress from a list file: read, match, and apply what the user ticked.

The same rules for every source. Nothing imports this module but the API, so it may ask
apps.clans what an import opens.
"""

import re
import unicodedata
from collections import defaultdict

from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from apps.clans.vault_selectors import open_vault_post_count
from apps.tracker.list_files import MAX_BYTES, Columns, Entry, read_list
from apps.tracker.models import Series, UserProgress
from apps.tracker.selectors import highest_unit, series_not_found
from apps.tracker.services import lock_progress_of
from common.errors import RuleViolation

REQUESTS_PER_HOUR = 30
UNMATCHED_SHOWN = 50


def _check_rate(user) -> None:
    key = f"list_import:{user.pk}"
    if cache.add(key, 1, timeout=3600):
        return
    try:
        count = cache.incr(key)
    except ValueError:  # it ran out in between
        cache.set(key, 1, timeout=3600)
        return
    if count > REQUESTS_PER_HOUR:
        raise RuleViolation(
            "too_many_imports", "That's a lot of imports. Try again in an hour.", status=429
        )


def title_key(title: str) -> str:
    """The same for titles that differ only in case, width, spaces or punctuation."""
    text = unicodedata.normalize("NFKC", title).replace("×", "x").casefold()
    return re.sub(r"[\W_]+", "", text)


def _series_ids_by_title() -> dict[tuple[str, str], set[int]]:
    found: dict[tuple[str, str], set[int]] = defaultdict(set)
    rows = Series.objects.filter(is_active=True).values_list("pk", "kind", "title", "title_native")
    for pk, kind, *titles in rows:
        for title in titles:
            if key := title_key(title):
                found[kind, key].add(pk)
    return found


def _match(entries: list[Entry]) -> tuple[dict[int, int], list[dict]]:
    """The one series each entry can mean, with its progress, and the entries that are unclear."""
    by_title = _series_ids_by_title()
    units: dict[int, set[int]] = defaultdict(set)
    titles: dict[int, str] = {}
    unmatched: list[dict] = []

    def report(title: str, reason: str) -> None:
        unmatched.append({"title": title, "reason": reason})

    for entry in entries:
        ids = by_title.get((entry.kind, title_key(entry.title)), set()) if entry.kind else set()
        if entry.unit is None:
            report(entry.title, "unclear_progress")
        elif not ids:
            report(entry.title, "not_found")
        elif len(ids) > 1:
            report(entry.title, "several_series")
        else:
            (series_id,) = ids
            units[series_id].add(entry.unit)
            titles.setdefault(series_id, entry.title)

    matched: dict[int, int] = {}
    for series_id, found in units.items():
        if len(found) == 1:
            (matched[series_id],) = found
        else:  # two seasons, perhaps: no telling how far that is in total
            report(titles[series_id], "repeated")
    return matched, unmatched


def _units_of(user, series_ids) -> dict[int, UserProgress]:
    rows = UserProgress.objects.filter(user=user, series__in=series_ids)
    return {row.series_id: row for row in rows}


def read_import(user, file, *, columns: Columns | None, default_kind: str) -> dict:
    """What the file would change. Saves nothing; the user picks from it."""
    _check_rate(user)
    if file.size > MAX_BYTES:
        raise RuleViolation(
            "file_too_large", "The file can be at most 5 MB.", status=413, field="file"
        )
    listed = read_list(file.read(), columns=columns, default_kind=default_kind)
    matched, unmatched = _match(listed.entries)
    current = _units_of(user, matched)
    matches, already = [], 0
    for series in Series.objects.filter(pk__in=matched).order_by("title", "pk"):
        unit = min(matched[series.pk], highest_unit(series))
        now = current[series.pk].unit if series.pk in current else 0
        if unit > now:
            matches.append({"series": series, "unit": unit, "current_unit": now})
        else:
            already += 1
    return {
        "column_names": listed.column_names,
        "columns": listed.columns,
        "matches": matches,
        "already_count": already,
        "unmatched_count": len(unmatched),
        "unmatched": unmatched[:UNMATCHED_SHOWN],
    }


def apply_import(user, entries: list[tuple[int, int]], *, dry_run: bool) -> dict:
    """Raise the user's progress to `entries` (series id, unit). Never lowers any.

    A dry run does the same work and rolls it back, so its numbers can't differ.
    """
    _check_rate(user)
    wanted = dict(entries)
    if len(wanted) != len(entries):
        raise RuleViolation("duplicate_series", "The same series is in there twice.")

    with transaction.atomic():
        lock_progress_of(user)
        series_by_id = Series.objects.in_bulk(wanted)
        if len(series_by_id) != len(wanted):
            raise series_not_found()
        current = _units_of(user, wanted)
        open_before = open_vault_post_count(user)
        now = timezone.now()
        new, raised = [], []
        for series_id, unit in wanted.items():
            unit = min(unit, highest_unit(series_by_id[series_id]))
            row = current.get(series_id)
            if unit <= (row.unit if row else 0):
                continue
            if row is None:
                row = UserProgress(user=user, series_id=series_id)
                new.append(row)
            else:
                raised.append(row)
            row.unit, row.source, row.updated_at = unit, UserProgress.Source.FILE, now
        UserProgress.objects.bulk_create(new, batch_size=500)
        # bulk_update doesn't set updated_at by itself.
        UserProgress.objects.bulk_update(raised, ["unit", "source", "updated_at"], batch_size=500)
        unlocks = open_vault_post_count(user) - open_before
        if dry_run:
            transaction.set_rollback(True)
    updated = len(new) + len(raised)
    return {"updated": updated, "unchanged": len(wanted) - updated, "unlocks": max(unlocks, 0)}
