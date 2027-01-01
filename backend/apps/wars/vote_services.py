"""Casting votes, and admins voiding dishonest ones."""

from collections.abc import Collection
from uuid import UUID

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.wars import ballot
from apps.wars.models import WarVote
from common.errors import RuleViolation

VOID_REASON_MAX = 200


def already_voted() -> RuleViolation:
    return RuleViolation("already_voted", "You already voted on this one.", status=409)


def cast_vote(user, duel_id: UUID, side: str, *, ip_hash: str = "") -> None:
    """Save a vote for the "left" or "right" drawing. It can't be changed afterwards."""
    war = ballot.open_war()
    ballot.check_may_vote(user)
    duel = ballot.votable_duels(war).filter(public_id=duel_id).select_related("match").first()
    if duel is None:
        raise RuleViolation("duel_not_found", "That duel isn't up for a vote.", status=404)
    if ballot.clans_of_voter(war, user) & {duel.match.clan_a_id, duel.match.clan_b_id}:
        raise ballot.cannot_vote("You can't vote on your own clan's duels.")
    choice = ballot.choice_of(side, user.pk, duel.pk)
    try:
        with transaction.atomic():
            # A voided vote still counts as having voted.
            WarVote.objects.create(duel=duel, voter=user, choice=choice, ip_hash=ip_hash)
    except IntegrityError:
        raise already_voted() from None


def void_votes(vote_ids: Collection[int], *, by, reason: str) -> int:
    """Stop counting these votes. They are kept, with who did it and why."""
    reason = reason.strip()[:VOID_REASON_MAX]
    if not reason:
        raise RuleViolation("reason_required", "Give a reason to void votes.")
    return WarVote.objects.filter(pk__in=vote_ids, voided_at__isnull=True).update(
        voided_at=timezone.now(), voided_by=by, void_reason=reason
    )
