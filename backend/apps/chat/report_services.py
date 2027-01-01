"""Reports about chat messages, for the SenkaiHub admins."""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.chat.access import message_not_found, open_message
from apps.chat.models import ChatMessageReport
from apps.clans.access import lock_user
from common.errors import RuleViolation


def report_message(reporter, message_id: int, *, reason: str) -> ChatMessageReport:
    message, _, _ = open_message(message_id, reporter)
    if not message.body:  # erased, so there is nothing left to look at
        raise message_not_found()
    with transaction.atomic():
        reporter = lock_user(reporter)  # so two at once can't both pass these checks
        mine = ChatMessageReport.objects.filter(reporter=reporter)
        if mine.filter(message=message, status=ChatMessageReport.Status.OPEN).exists():
            raise RuleViolation(
                "already_reported",
                "You already reported this message. We're looking at it.",
                status=409,
            )
        since = timezone.now() - timedelta(hours=24)
        if mine.filter(created_at__gt=since).count() >= settings.CHAT_REPORTS_PER_DAY:
            raise RuleViolation(
                "too_many_reports", "You've sent a lot of reports. Try again tomorrow.", status=429
            )
        return ChatMessageReport.objects.create(
            reporter=reporter, message=message, reason=reason, body_snapshot=message.body
        )


def resolve_report(report_id: int, *, confirmed: bool, by) -> bool:
    """Confirm or dismiss an open report. False if someone already did.

    It doesn't delete the message: that is a decision of its own.
    """
    Status = ChatMessageReport.Status
    return bool(
        ChatMessageReport.objects.filter(pk=report_id, status=Status.OPEN).update(
            status=Status.CONFIRMED if confirmed else Status.DISMISSED,
            resolved_by=by,
            resolved_at=timezone.now(),
        )
    )
