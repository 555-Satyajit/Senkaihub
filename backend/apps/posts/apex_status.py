"""Apex eligibility predicates (apex_status and provenance). The writes live in services.py."""

from django.db.models import Q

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
