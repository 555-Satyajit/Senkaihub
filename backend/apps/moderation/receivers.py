"""Reactions to moderation signals, connected in ModerationConfig.ready()."""

from django.contrib.auth import get_user_model
from django.db.models import F

from .models import IntegritySignal
from .services import lock_reporters


def credit_reporters(sender, integrity_signal: IntegritySignal, **kwargs) -> None:
    """Teach the trust system who reports accurately.

    resolve_signal sends this once per signal, in its own transaction, and a reporter has at most
    one report per signal, so each report is counted exactly once.
    """
    if integrity_signal.kind != IntegritySignal.Kind.REPORT:
        return
    confirmed = integrity_signal.status == IntegritySignal.Status.CONFIRMED
    counter = "reports_upheld" if confirmed else "reports_rejected"
    reporters = lock_reporters([integrity_signal])
    get_user_model().objects.filter(pk__in=reporters).update(**{counter: F(counter) + 1})
