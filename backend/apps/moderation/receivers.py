"""Reactions to moderation signals, connected in ModerationConfig.ready()."""

from django.contrib.auth import get_user_model
from django.db.models import F
from django.dispatch import receiver

from .models import IntegritySignal, Report
from .signals import integrity_signal_resolved


@receiver(integrity_signal_resolved, dispatch_uid="moderation.credit_reporters")
def credit_reporters(sender, integrity_signal: IntegritySignal, **kwargs) -> None:
    """Teach the trust system who reports accurately.

    resolve_signal sends this once per signal, in its own transaction, and a reporter has at most
    one report per signal, so each report is counted exactly once.
    """
    if integrity_signal.kind != IntegritySignal.Kind.REPORT:
        return
    confirmed = integrity_signal.status == IntegritySignal.Status.CONFIRMED
    counter = "reports_upheld" if confirmed else "reports_rejected"
    reporters = Report.objects.filter(signal=integrity_signal).order_by().values("reporter_id")
    get_user_model().objects.filter(pk__in=reporters).update(**{counter: F(counter) + 1})
