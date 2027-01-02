from django.core.management.base import BaseCommand, CommandError

from apps.tracker.kitsu import KitsuError
from apps.tracker.kitsu_sync import DEFAULT_KINDS, sync_kitsu_catalogue
from apps.tracker.models import KitsuSyncState, SeriesKind


class Command(BaseCommand):
    """Sync popular Anime, Manga, Manhwa, and Manhua from Kitsu into Postgres + R2."""

    help = "Sync popular Anime, Manga, Manhwa, and Manhua from Kitsu with WebP posters in R2."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--per-kind",
            type=int,
            default=100,
            help="How many titles to fetch per kind (default: 100).",
        )
        parser.add_argument(
            "--kinds",
            type=str,
            default=",".join(DEFAULT_KINDS),
            help="Comma-separated kinds: anime,manga,manhwa,manhua.",
        )
        parser.add_argument(
            "--offset",
            type=int,
            default=None,
            help="Explicit starting offset (does not modify saved daily offset).",
        )
        parser.add_argument(
            "--reset-offset",
            action="store_true",
            help="Reset saved offsets back to 0 before syncing.",
        )
        parser.add_argument(
            "--skip-images",
            action="store_true",
            help="Skip downloading/converting/uploading WebP posters and banners to R2.",
        )

    def handle(
        self,
        *args,
        per_kind: int,
        kinds: str,
        offset: int | None,
        reset_offset: bool,
        skip_images: bool,
        **options,
    ) -> None:
        if per_kind < 1:
            raise CommandError("--per-kind must be at least 1.")
        valid = set(SeriesKind.values)
        chosen = tuple(k.strip().lower() for k in kinds.split(",") if k.strip())
        invalid = [k for k in chosen if k not in valid]
        if not chosen or invalid:
            raise CommandError(f"Unknown kinds: {', '.join(invalid)}. Use: {', '.join(valid)}.")
        if reset_offset:
            KitsuSyncState.objects.filter(kind__in=chosen).update(next_offset=0)
        try:
            report = sync_kitsu_catalogue(
                per_kind=per_kind,
                kinds=chosen,
                start_offset=offset,
                skip_images=skip_images,
            )
        except KitsuError as exc:
            raise CommandError(str(exc)) from None

        self.stdout.write(
            self.style.SUCCESS(
                f"{report.created} created, {report.updated} updated, "
                f"{report.skipped_curated} curated skipped, "
                f"{report.images_uploaded} WebP images uploaded to R2 "
                f"({report.image_errors} image errors), "
                f"{report.relations_linked} season/relation links saved. "
                f"Next offsets: {report.per_kind_offsets}"
            )
        )
