"""Verified OC: an artist's private proof that a post is their own work, and its review."""

from collections.abc import Collection
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from apps.media.services import claim_proof_uploads, discard_proof_uploads
from common.errors import RuleViolation

from .models import OriginalProof, Post
from .services import bump_gallery_cache_version

MAX_PROOF_IMAGES = 3


def _own_post(user, public_id: UUID) -> Post:
    """The user's post, locked, so two proofs (or a delete) can't pass each other."""
    post = Post.objects.select_for_update().filter(public_id=public_id, author=user).first()
    if post is None:
        raise RuleViolation("not_found", "Post not found.", status=404)
    return post


@transaction.atomic
def submit_proof(
    user, public_id: UUID, *, upload_ids: Collection[UUID], note: str = ""
) -> OriginalProof:
    """Attach 1-3 of the author's ready proof uploads to a post, for an admin to review."""
    post = _own_post(user, public_id)
    if post.provenance != Post.Provenance.ORIGINAL or not post.image_url:
        raise RuleViolation(
            "proof_not_allowed", "Only image posts marked as original can be verified.", status=422
        )
    # An excluded post is accepted like any other: refusing it here would tell the author.
    statuses = set(post.proofs.values_list("status", flat=True))
    if OriginalProof.Status.APPROVED in statuses:
        # Neutral on purpose: an exclusion took the badge away and the author isn't told.
        raise RuleViolation(
            "proof_approved", "Your proof for this post was already reviewed.", status=409
        )
    if OriginalProof.Status.PENDING in statuses:
        raise RuleViolation("proof_pending", "Your proof is already being reviewed.", status=409)
    if not 1 <= len(set(upload_ids)) <= MAX_PROOF_IMAGES:
        raise RuleViolation(
            "proof_image_count", f"Add 1 to {MAX_PROOF_IMAGES} process images.", status=422
        )
    proof = OriginalProof.objects.create(post=post, note=note.strip())
    proof.uploads.set(claim_proof_uploads(user, upload_ids))
    return proof


def latest_proof(user, public_id: UUID) -> OriginalProof | None:
    """The newest proof of the user's own post, or None if there is none yet."""
    post = Post.objects.filter(public_id=public_id, author=user).first()
    if post is None:
        raise RuleViolation("not_found", "Post not found.", status=404)
    return post.proofs.order_by("-pk").first()


def review_proof(proof_id: int, *, approve: bool, by) -> OriginalProof:
    """Approve (the post gets its badge) or reject (the files are deleted) a pending proof.

    Never touches integrity signals or a hold: a proof is evidence, and those are decided apart.
    """
    with transaction.atomic():
        # The post first, as everywhere else that changes it.
        post = Post.objects.select_for_update(of=("self",)).filter(proofs=proof_id).first()
        proof = OriginalProof.objects.select_for_update().filter(pk=proof_id).first()
        if post is None or proof is None:
            raise RuleViolation("not_found", "That post or proof was deleted.", status=404)
        if proof.status != OriginalProof.Status.PENDING:
            raise RuleViolation(
                "already_reviewed", "Another admin already reviewed that proof.", status=409
            )
        if approve and post.apex_status == Post.ApexStatus.EXCLUDED:
            raise RuleViolation(
                "post_excluded", "This post is excluded, so it can't be verified.", status=409
            )
        proof.status = OriginalProof.Status.APPROVED if approve else OriginalProof.Status.REJECTED
        proof.reviewed_by, proof.reviewed_at = by, timezone.now()
        proof.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        if approve:
            Post.objects.filter(pk=post.pk).update(is_verified_oc=True)
            transaction.on_commit(bump_gallery_cache_version, robust=True)
        else:
            discard_proof_uploads(proof.uploads.all())
    return proof


def discard_files_of_deleted_proof(sender, instance: OriginalProof, **kwargs) -> None:
    """However a post is deleted (author, admin, account), its proof files go with it."""
    discard_proof_uploads(instance.uploads.all())
