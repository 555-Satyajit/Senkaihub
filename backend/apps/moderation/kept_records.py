"""The little that is kept of an erased account that was struck, banned from The Apex or locked.

Otherwise deleting an account would wipe its record, and its owner could return the same day. See
KeptRecord for what it holds.
"""

import hashlib
import hmac
from datetime import timedelta

from allauth.socialaccount.models import SocialAccount
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.users import age

from .models import KeptRecord, Strike


def _hash(provider: str, uid: str) -> str:
    """Keyed, because anybody could go through all of Google's ids with a plain hash."""
    key = settings.ACCOUNT_HASH_SECRET.encode()
    return hmac.new(key, f"{provider}:{uid}".encode(), hashlib.sha256).hexdigest()


def keep_record(sender, instance, **kwargs) -> None:
    """Runs before any user is deleted (see apps.py), in the same transaction."""
    now = timezone.now()
    strikes = list(Strike.objects.active(now).filter(user=instance).order_by("pk"))
    banned_until = instance.apex_banned_until
    if banned_until is not None and banned_until <= now:
        banned_until = None
    was_locked = not instance.is_active and not _is_too_young(instance)
    ends = [strike.expires_at for strike in strikes]
    if banned_until is not None:
        ends.append(banned_until)
    if was_locked:
        ends.append(now + timedelta(days=settings.LOCKED_RECORD_DAYS))
    if not ends:
        return
    record = {
        "strikes": [
            {
                "reason": strike.reason,
                "created_at": strike.created_at.isoformat(),
                "expires_at": strike.expires_at.isoformat(),
            }
            for strike in strikes
        ],
        "apex_banned_until": banned_until,
        "was_locked": was_locked,
        "keep_until": max(ends),
    }
    for account in SocialAccount.objects.filter(user=instance):
        KeptRecord.objects.update_or_create(
            account_hash=_hash(account.provider, account.uid), defaults=record
        )


def _is_too_young(user) -> bool:
    """Locked over their age, not over what they did. Signing up asks for it again."""
    born = user.date_of_birth
    return born is not None and not age.is_old_enough(born, age.utc_today())


def _standing(provider: str, uid: str):
    return KeptRecord.objects.filter(
        account_hash=_hash(provider, uid), keep_until__gt=timezone.now()
    )


def is_locked_out(provider: str, uid: str) -> bool:
    return _standing(provider, uid).filter(was_locked=True).exists()


def restore_record(user, provider: str, uid: str) -> None:
    """The person is back with a new account: what hasn't run out applies to it again."""
    with transaction.atomic():
        record = _standing(provider, uid).select_for_update().first()
        if record is None:
            return
        now = timezone.now()
        for kept in record.strikes:
            expires_at = parse_datetime(kept["expires_at"])
            if expires_at <= now:
                continue
            strike = Strike.objects.create(
                user=user, reason=kept["reason"], issued_by=None, expires_at=expires_at
            )
            # The day it was issued, from which a ban is worked out again (strike_services).
            Strike.objects.filter(pk=strike.pk).update(
                created_at=parse_datetime(kept["created_at"])
            )
        user.apex_banned_until = record.apex_banned_until
        user.save(update_fields=["apex_banned_until"])
        record.delete()  # it belongs to the account again


def delete_expired_records() -> int:
    return KeptRecord.objects.filter(keep_until__lte=timezone.now()).delete()[0]
