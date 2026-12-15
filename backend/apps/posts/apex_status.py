"""Apex eligibility rules: the apex_status switch and the provenance rule. Feed is untouched."""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Post

ApexStatus = Post.ApexStatus
Provenance = Post.Provenance
MAX_REASON = 200


def _transition(post: Post, *, allowed_from: set[str], to: str, reason: str) -> bool:
    """Move post to `to` if its locked DB status is in allowed_from. True if it changed."""
    with transaction.atomic():
        current = Post.objects.select_for_update().only("apex_status").get(pk=post.pk)
        if current.apex_status not in allowed_from:
            post.apex_status = current.apex_status
            return False
        post.apex_status = to
        post.apex_status_reason = reason.strip()[:MAX_REASON]
        post.apex_status_changed_at = timezone.now()
        post.save(update_fields=["apex_status", "apex_status_reason", "apex_status_changed_at"])
    return True


def hold_post(post: Post, reason: str) -> bool:
    """eligible -> held. A no-op if the post is already held or excluded."""
    return _transition(post, allowed_from={ApexStatus.ELIGIBLE}, to=ApexStatus.HELD, reason=reason)


def release_post(post: Post) -> bool:
    """held -> eligible only; never un-excludes a post."""
    return _transition(post, allowed_from={ApexStatus.HELD}, to=ApexStatus.ELIGIBLE, reason="")


def exclude_post(post: Post, reason: str) -> bool:
    """Any status -> excluded."""
    return _transition(
        post,
        allowed_from={ApexStatus.ELIGIBLE, ApexStatus.HELD},
        to=ApexStatus.EXCLUDED,
        reason=reason,
    )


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
