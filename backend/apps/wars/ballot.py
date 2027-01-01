"""What a voter is shown: two drawings, and nothing that says whose they are or who is winning."""

import hashlib
import hmac
from random import SystemRandom
from uuid import UUID

from django.conf import settings
from django.db.models import Count, Exists, OuterRef, Q, QuerySet

from apps.clans.models import Clan, ClanEvent, ClanMembership
from apps.posts.models import Post
from apps.wars import access
from apps.wars.models import War, WarDuel, WarVote
from common.errors import RuleViolation

MAX_SKIPPED = 50

# What can happen to somebody's place in a clan. The founder is the actor of `created`; everyone
# else is the target.
_CAME = (ClanEvent.Kind.CREATED, ClanEvent.Kind.JOINED)
_WENT = (ClanEvent.Kind.LEFT, ClanEvent.Kind.KICKED, ClanEvent.Kind.BANNED)


def cannot_vote(message: str) -> RuleViolation:
    return RuleViolation("cannot_vote", message, status=403)


def voting_closed() -> RuleViolation:
    return RuleViolation("voting_closed", "Voting isn't open right now.", status=409)


def open_war() -> War:
    war = access.current_war()
    if war is None:
        raise access.no_current_war()
    if not access.is_open(war, War.Status.VOTING, war.voting_closes_at):
        raise voting_closed()
    return war


def check_may_vote(user) -> None:
    if user.trust_level < settings.WAR_MIN_VOTER_TRUST_LEVEL:
        # Trust levels are never shown, so the message doesn't mention them.
        raise cannot_vote("New accounts can't vote yet. Join in for a few days, then come back.")


def clans_of_voter(war: War, user) -> set[int]:
    """The clans whose duels this person may not judge: the one they are in now, and the one they
    were in when registration closed."""
    now_in = ClanMembership.objects.filter(user=user).values_list("clan_id", flat=True)
    events = (
        ClanEvent.objects.filter(
            Q(target=user, kind__in=(ClanEvent.Kind.JOINED, *_WENT))
            | Q(actor=user, kind=ClanEvent.Kind.CREATED),
            clan__war_registrations__war=war,
            created_at__lte=war.registration_closes_at,
        )
        .order_by("created_at", "pk")
        .values_list("clan_id", "kind")
    )
    last_event = dict(events)  # a later event replaces an earlier one
    return set(now_in) | {clan_id for clan_id, kind in last_event.items() if kind in _CAME}


def votable_duels(war: War) -> QuerySet[WarDuel]:
    """Duels that a vote can decide. Where a drawing is missing the other one wins anyway."""
    duels = WarDuel.objects.filter(match__war=war).exclude(
        Q(match__clan_a__status=Clan.Status.DISBANDED)
        | Q(match__clan_b__status=Clan.Status.DISBANDED)
    )
    for side in ("entry_a", "entry_b"):
        duels = duels.filter(**{f"{side}__post__isnull": False}).exclude(
            Q(**{f"{side}__blind_image_url": ""})
            | Q(**{f"{side}__post__apex_status": Post.ApexStatus.EXCLUDED})
        )
    return duels


def left_choice(voter_id: int, duel_id: int) -> str:
    """Which entry this voter sees on the left. Always the same for them, so a reload changes
    nothing, and half and half across voters."""
    message = f"{voter_id}:{duel_id}".encode()
    digest = hmac.new(settings.WAR_BALLOT_SECRET.encode(), message, hashlib.sha256).digest()
    return WarVote.Choice.A if digest[0] % 2 else WarVote.Choice.B


def choice_of(side: str, voter_id: int, duel_id: int) -> str:
    """Translate "left" or "right" back into the entry it was for this voter."""
    left = left_choice(voter_id, duel_id)
    if side == "left":
        return left
    return WarVote.Choice.B if left == WarVote.Choice.A else WarVote.Choice.A


def _parse_skip(skip: str) -> set[UUID]:
    ids = [part for part in skip.split(",") if part]
    try:
        if len(ids) > MAX_SKIPPED:
            raise ValueError("too many")
        return {UUID(part) for part in ids}
    except ValueError:
        raise RuleViolation("invalid_skip", "That list isn't valid.", field="skip") from None


def next_duel(user, skip: str = "") -> dict:
    """The next duel for this voter. `remaining` also counts the skipped ones, so with duels
    remaining and none returned, it is time to go through those again."""
    skipped = _parse_skip(skip)
    war = open_war()
    check_may_vote(user)
    own = clans_of_voter(war, user)
    voted = WarVote.objects.filter(duel=OuterRef("pk"), voter=user)
    duels = list(
        votable_duels(war)
        .exclude(Q(match__clan_a__in=own) | Q(match__clan_b__in=own))
        .exclude(Exists(voted))
        .annotate(vote_count=Count("votes", filter=Q(votes__voided_at__isnull=True)))
        .select_related("entry_a", "entry_b")
    )
    waiting = [duel for duel in duels if duel.public_id not in skipped]
    if not waiting:
        return {"duel": None, "remaining": len(duels)}
    # The fewest votes first, so that every duel gets enough of them.
    fewest = min(duel.vote_count for duel in waiting)
    duel = SystemRandom().choice([duel for duel in waiting if duel.vote_count == fewest])
    images = [duel.entry_a.blind_image_url, duel.entry_b.blind_image_url]
    if left_choice(user.pk, duel.pk) == WarVote.Choice.B:
        images.reverse()
    return {
        "duel": {
            "id": duel.public_id,
            "theme": war.theme.title,
            "left": {"image_url": images[0]},
            "right": {"image_url": images[1]},
        },
        "remaining": len(duels),
    }
