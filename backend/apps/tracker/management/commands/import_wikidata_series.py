from django.core.management.base import BaseCommand, CommandError

from apps.tracker.catalogue_services import import_catalogue
from apps.tracker.wikidata import WikidataError


class Command(BaseCommand):
    """Import the series catalogue from Wikidata. Run by hand; safe to run again."""

    help = "Import anime and manga from Wikidata (public domain). Never changes curated series."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--limit", type=int, help="At most this many anime and this many manga (local use)."
        )

    def handle(self, *args, limit: int | None = None, **options) -> None:
        if limit is not None and limit < 1:
            raise CommandError("--limit must be at least 1.")
        try:
            report = import_catalogue(limit=limit)
        except WikidataError as exc:
            raise CommandError(f"{exc} What was saved stays; run it again to finish.") from None

        for reason, ids in report.skipped.items():
            self.stdout.write(f"Skipped, {reason}: {len(ids)} ({', '.join(ids)})")
        if report.taken_ids:
            self.stdout.write(
                f"IDs that belong to another series: {len(report.taken_ids)} "
                f"({', '.join(report.taken_ids)})"
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"{report.created} created, {report.updated} updated, "
                f"{report.unchanged} unchanged, {report.skipped_count} skipped."
            )
        )
