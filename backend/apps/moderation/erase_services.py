"""What the moderation tables say about somebody whose account is being erased."""

from django.db.models import Q, Value
from django.db.models.functions import Concat, Substr

from apps.chat.models import ChatMessageReport
from apps.posts.models import HallOfFameEntry, Post

from .models import IntegritySignal

NOBODY = "a deleted account"


def erase_evidence(user) -> None:
    """Remove the evidence about them, and their name or id from the evidence about others.

    Reports of the person, their posts and their comments go with the account. What they reported
    themselves stays, without their name. The caller is in a transaction and holds their posts.
    """
    about_them = Q(subject_user=user) | Q(post__author=user) | Q(upload__owner=user)
    IntegritySignal.objects.filter(about_them).delete()
    # A report outlives its message, with the text.
    ChatMessageReport.objects.filter(message__author=user).delete()

    Kind = IntegritySignal.Kind
    for signal in IntegritySignal.objects.filter(
        kind=Kind.DUPLICATE_IMAGE, details__by=user.username
    ):
        signal.details["by"] = NOBODY
        signal.save(update_fields=["details"])
    for signal in IntegritySignal.objects.filter(kind=Kind.SHARD_ANOMALY).iterator():
        if (details := _without_id(signal.details, user.pk)) != signal.details:
            signal.details = details
            signal.save(update_fields=["details"])
    _erase_admin_name(user.username)


def _without_id(details: dict, user_id: int) -> dict:
    """Checks list the accounts they found as `users`, or as `clusters` of them."""

    def cleaned(found):
        if not isinstance(found, dict):
            return found
        found = dict(found)
        if "users" in found:
            found["users"] = [pk for pk in found["users"] if pk != user_id]
        if "clusters" in found:
            found["clusters"] = [[pk for pk in c if pk != user_id] for c in found["clusters"]]
        return found

    return {key: cleaned(value) for key, value in details.items()}


def _erase_admin_name(username: str) -> None:
    """Decisions on posts and winners begin with "admin <username>", then maybe ": <note>"."""
    signed = f"admin {username}"
    for model, field in ((Post, "apex_status_reason"), (HallOfFameEntry, "revoked_reason")):
        by_them = Q(**{field: signed}) | Q(**{f"{field}__startswith": f"{signed}:"})
        unsigned = Concat(Value(f"admin {NOBODY}"), Substr(field, len(signed) + 1))
        max_length = model._meta.get_field(field).max_length
        model.objects.filter(by_them).update(**{field: Substr(unsigned, 1, max_length)})
