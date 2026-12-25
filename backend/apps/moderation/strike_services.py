"""Strikes: the consequence of confirmed theft or undisclosed AI. They expire on their own."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.users.services import recompute_trust_levels
from common.errors import RuleViolation

from .models import IntegritySignal, Strike
from .services import record_signal

# Strikes for these also ban the user from The Apex for APEX_BAN_DAYS.
APEX_BAN_REASONS = (Strike.Reason.STOLEN_ART, Strike.Reason.UNDISCLOSED_AI)


def _lock_user(user_id: int):
    """Strikes of one user are issued and revoked one at a time. no_key, as in users.services."""
    users = get_user_model().objects.select_for_update(no_key=True)
    user = users.filter(pk=user_id).first()
    if user is None:
        raise RuleViolation("not_found", "User not found.", status=404)
    return user


def _set_ban(user, until) -> None:
    if user.apex_banned_until != until:
        user.apex_banned_until = until
        user.save(update_fields=["apex_banned_until"])


def _recompute_trust(user) -> None:
    recompute_trust_levels(get_user_model().objects.filter(pk=user.pk))


def _ask_for_review(user, active: int) -> None:
    """Too many active strikes: an admin decides what happens. One open request at a time."""
    kind = IntegritySignal.Kind.STRIKE_LIMIT
    if IntegritySignal.objects.filter(
        kind=kind, subject_user=user, status=IntegritySignal.Status.OPEN
    ).exists():
        return
    record_signal(
        kind=kind,
        severity=IntegritySignal.Severity.HIGH,
        subject_user=user,
        details={"active_strikes": active},
    )


def issue_strike(user, reason: str, *, by, signal: IntegritySignal | None = None) -> Strike:
    """Give a user one strike, ban them from The Apex if it calls for it, and lower their trust.

    A signal can lead to one strike only. A later ban extends an earlier one, never shortens it.
    """
    reason = Strike.Reason(reason)
    now = timezone.now()
    with transaction.atomic():
        user = _lock_user(user.pk)
        if signal is not None and Strike.objects.filter(signal=signal).exists():
            raise RuleViolation(
                "already_struck", "This signal already led to a strike.", status=409
            )
        strike = Strike.objects.create(
            user=user,
            reason=reason,
            signal=signal,
            issued_by=by,
            expires_at=now + timedelta(days=settings.STRIKE_DURATION_DAYS),
        )
        if reason in APEX_BAN_REASONS:
            until = now + timedelta(days=settings.APEX_BAN_DAYS)
            _set_ban(user, max(user.apex_banned_until or until, until))
        active = Strike.objects.active(now).filter(user=user).count()
        if active >= settings.STRIKE_REVIEW_THRESHOLD:
            _ask_for_review(user, active)
        _recompute_trust(user)
    return strike


def refresh_after_removal(user_id: int) -> None:
    """Recompute a user's ban and trust from the strikes that still stand."""
    with transaction.atomic():
        user = _lock_user(user_id)
        latest = Strike.objects.filter(
            user=user, reason__in=APEX_BAN_REASONS, revoked_at__isnull=True
        ).aggregate(latest=Max("created_at"))["latest"]
        _set_ban(user, latest and latest + timedelta(days=settings.APEX_BAN_DAYS))
        _recompute_trust(user)


def revoke_strike(strike: Strike, by) -> None:
    """Undo a strike issued by mistake, with the ban time and the trust it cost."""
    with transaction.atomic():
        _lock_user(strike.user_id)
        now = timezone.now()
        revoked = Strike.objects.filter(pk=strike.pk, revoked_at__isnull=True).update(
            revoked_at=now, revoked_by=by
        )
        if not revoked:
            raise RuleViolation(
                "already_revoked", "This strike is already revoked or deleted.", status=409
            )
        strike.revoked_at, strike.revoked_by = now, by
        refresh_after_removal(strike.user_id)
