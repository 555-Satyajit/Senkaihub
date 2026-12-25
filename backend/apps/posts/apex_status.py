"""Apex eligibility predicates (status, provenance, bans, shards). Writes live in services.py."""

from datetime import datetime

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from .models import Post

ApexStatus = Post.ApexStatus
Provenance = Post.Provenance


def apex_allowed_q(prefix: str = "") -> Q:
    """Q for posts The Apex may show. prefix="post__" filters a related model."""
    return Q(**{f"{prefix}apex_status": ApexStatus.ELIGIBLE})


def provenance_apex_q(prefix: str = "") -> Q:
    """Q for posts whose provenance may compete in The Apex.

    Originals compete in any category, AI-assisted and AI-generated work only in AI categories,
    and reposts never.
    """
    return Q(**{f"{prefix}provenance": Provenance.ORIGINAL}) | Q(
        **{
            f"{prefix}provenance__in": [Provenance.AI_ASSISTED, Provenance.AI_GENERATED],
            f"{prefix}category__is_ai_category": True,
        }
    )


def not_banned_q(now: datetime | None = None, prefix: str = "author__") -> Q:
    """Q for authors no strike keeps out of The Apex. prefix="" filters User directly."""
    field = f"{prefix}apex_banned_until"
    return Q(**{f"{field}__isnull": True}) | Q(**{f"{field}__lte": now or timezone.now()})


def is_apex_banned(user, now: datetime | None = None) -> bool:
    """The same check on a loaded user."""
    until = user.apex_banned_until
    return until is not None and until > (now or timezone.now())


def shard_counts_for_apex(*, user_id: int, trust_level: int, author_id: int) -> bool:
    """Whether a new Soul Shard counts for The Apex: never your own, and only from trusted users."""
    return user_id != author_id and trust_level >= settings.APEX_MIN_SHARDER_TRUST_LEVEL
