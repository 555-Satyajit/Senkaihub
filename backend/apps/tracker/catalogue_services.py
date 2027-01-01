"""Saves what wikidata.py reads. Safe to run again: series are matched by their Wikidata id."""

from dataclasses import dataclass, field

from django.db import transaction
from django.db.models import Q

from apps.tracker import wikidata
from apps.tracker.models import Series, SeriesExternalId
from apps.tracker.wikidata import Item

FIELDS = ("title", "title_native", "total_units")


@dataclass
class Report:
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    skipped: dict[str, list[str]] = field(default_factory=dict)  # reason -> Wikidata ids
    taken_ids: list[str] = field(default_factory=list)  # IDs that belong to another series

    def skip(self, reason: str, wikidata_id: str) -> None:
        self.skipped.setdefault(reason, []).append(wikidata_id)

    @property
    def skipped_count(self) -> int:
        return sum(len(ids) for ids in self.skipped.values())


def _may_save(item: Item, existing: Series | None, report: Report) -> bool:
    if not item.title:
        report.skip("no English label", item.wikidata_id)
    elif existing is not None and existing.is_curated:
        report.skip("edited by an admin", item.wikidata_id)
    elif existing is not None and existing.kind != item.kind:
        # Its vaults and everyone's progress count in the old unit.
        report.skip("changed between anime and manga", item.wikidata_id)
    else:
        return True
    return False


def _owners(items: list[Item]) -> dict[tuple[str, str, str], int]:
    """Which series has each of these external IDs already."""
    wanted = Q(pk__in=[])
    for provider in SeriesExternalId.Provider.values:
        for kind in {item.kind for item in items}:
            ids = {
                number
                for item in items
                if item.kind == kind
                for name, number in item.external_ids
                if name == provider
            }
            wanted |= Q(provider=provider, kind=kind, external_id__in=ids)
    rows = SeriesExternalId.objects.filter(wanted)
    return {(row.provider, row.kind, row.external_id): row.series_id for row in rows}


@transaction.atomic
def save_page(items: list[Item], report: Report) -> None:
    """Create or update one page of series."""
    # Locked, so that an admin who saves one of them meanwhile isn't overwritten.
    existing = {
        series.wikidata_id: series
        for series in Series.objects.select_for_update().filter(
            wikidata_id__in=[item.wikidata_id for item in items]
        )
    }
    wanted = [item for item in items if _may_save(item, existing.get(item.wikidata_id), report)]
    new = Series.objects.bulk_create(
        Series(
            wikidata_id=item.wikidata_id,
            kind=item.kind,
            **{name: getattr(item, name) for name in FIELDS},
        )
        for item in wanted
        if item.wikidata_id not in existing
    )
    saved = existing | {series.wikidata_id: series for series in new}

    changed: set[str] = set()
    for item in wanted:
        series = saved[item.wikidata_id]
        for name in FIELDS:
            if getattr(series, name) != getattr(item, name):
                setattr(series, name, getattr(item, name))
                changed.add(item.wikidata_id)
    Series.objects.bulk_update([saved[wikidata_id] for wikidata_id in changed], FIELDS)

    owners = _owners(wanted)
    links = []
    for item in wanted:
        series = saved[item.wikidata_id]
        for provider, number in item.external_ids:
            owner = owners.setdefault((provider, item.kind, number), series.pk)
            if owner != series.pk:
                report.taken_ids.append(f"{provider} {item.kind} {number} ({item.wikidata_id})")
                continue
            links.append(
                SeriesExternalId(
                    series=series, kind=item.kind, provider=provider, external_id=number
                )
            )
    known = set(
        SeriesExternalId.objects.filter(series__in=[link.series_id for link in links]).values_list(
            "provider", "kind", "external_id"
        )
    )
    links = [link for link in links if (link.provider, link.kind, link.external_id) not in known]
    SeriesExternalId.objects.bulk_create(links)
    changed |= {link.series.wikidata_id for link in links if link.series.wikidata_id in existing}

    report.created += len(new)
    report.updated += len(changed)
    report.unchanged += len(wanted) - len(new) - len(changed)


def import_catalogue(*, limit: int | None = None) -> Report:
    """Import anime and manga, at most `limit` of each. Pages saved before an error stay."""
    report = Report()
    catalogue = wikidata.fetch_ids()
    for wikidata_id in catalogue.mixed:
        report.skip("both an anime and a manga", wikidata_id)
    for kind, ids in catalogue.ids.items():
        for items in wikidata.fetch_items(kind, ids[:limit]):
            save_page(items, report)
    return report
