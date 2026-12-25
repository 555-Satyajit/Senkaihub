from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.posts.apex_services import compute_hall_of_fame_by_scope
from apps.posts.periods import PeriodType, latest_closed_period_key


class Command(BaseCommand):
    help = "Compute and persist Apex Hall of Fame winners for a given period."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--period-type",
            required=True,
            choices=("weekly", "monthly", "yearly"),
            help="Hall of Fame period type.",
        )
        parser.add_argument(
            "--period-key",
            default=None,
            help="UTC period key (defaults to the latest closed period).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Rebuild provisional entries; published, manual and revoked rows stay.",
        )
        parser.add_argument(
            "--allow-open",
            action="store_true",
            help="Allow computing a period that has not closed yet.",
        )

    def handle(self, *args, **options) -> None:
        period_type: PeriodType = options["period_type"]
        now = timezone.now()
        period_key: str = options["period_key"] or latest_closed_period_key(period_type, now)
        force: bool = options["force"]
        allow_open: bool = options["allow_open"]

        try:
            counts = compute_hall_of_fame_by_scope(
                period_type,
                period_key,
                force=force,
                allow_open=allow_open,
                now=now,
            )
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        total = sum(counts.values())
        self.stdout.write(f"Hall of Fame {period_type} {period_key}:")
        for scope, written in counts.items():
            self.stdout.write(f"  {scope}: {written}")
        self.stdout.write(self.style.SUCCESS(f"Total written: {total}"))
