"""Reports about clans. They stay out of the integrity queue, which is built around posts."""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.clans import access
from common.errors import RuleViolation

from .models import ClanReport
from .report_services import MAX_REPORT_NOTE


def report_clan(reporter, slug: str, *, reason: str, note: str = "") -> ClanReport:
    clan, _ = access.visible_clan(slug, reporter)
    note = note.strip().replace("\x00", "")
    if len(note) > MAX_REPORT_NOTE:
        raise RuleViolation("note_too_long", f"Notes can be up to {MAX_REPORT_NOTE} characters.")
    with transaction.atomic():
        reporter = access.lock_user(reporter)  # so two at once can't both pass these checks
        mine = ClanReport.objects.filter(reporter=reporter)
        if mine.filter(clan=clan, status=ClanReport.Status.OPEN).exists():
            raise RuleViolation(
                "already_reported",
                "You already reported this clan. We're looking at it.",
                status=409,
            )
        since = timezone.now() - timedelta(hours=24)
        if mine.filter(created_at__gt=since).count() >= settings.CLAN_REPORTS_PER_DAY:
            raise RuleViolation(
                "too_many_reports", "You've sent a lot of reports. Try again tomorrow.", status=429
            )
        return ClanReport.objects.create(reporter=reporter, clan=clan, reason=reason, note=note)


def resolve_clan_report(report_id: int, *, confirmed: bool, by) -> bool:
    """Confirm or dismiss an open report. False if someone already did.

    It changes nothing about the clan: suspending it is a decision of its own.
    """
    status = ClanReport.Status.CONFIRMED if confirmed else ClanReport.Status.DISMISSED
    return bool(
        ClanReport.objects.filter(pk=report_id, status=ClanReport.Status.OPEN).update(
            status=status, resolved_by=by, resolved_at=timezone.now()
        )
    )
