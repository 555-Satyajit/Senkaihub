from typing import Annotated
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Query, Router, Status
from ninja.throttling import BaseThrottle, UserRateThrottle

from apps.flags.decorators import require_feature
from apps.wars import (
    ballot,
    entry_services,
    registration_services,
    result_selectors,
    selectors,
    vote_services,
)
from apps.wars.schemas import (
    BallotOut,
    VoteIn,
    WarEntryIn,
    WarEntryOut,
    WarLeaderboardOut,
    WarLineupIn,
    WarOut,
    WarResultsOut,
    WarScheduleOut,
)
from common.auth import onboarded_auth, viewer_of
from common.errors import ErrorOut
from common.ip_hash import hash_ip

router = Router(tags=["wars"])


class VoteThrottle(UserRateThrottle):
    scope = "war_votes"  # its own count, apart from other endpoints limited per user


def _errors(*statuses: int) -> dict[int, type[ErrorOut]]:
    # 400 also covers FEATURE_DISABLED, which every endpoint here can answer.
    return dict.fromkeys((400, *statuses), ErrorOut)


@router.get("/schedule", response={200: WarScheduleOut, **_errors()}, auth=None)
@require_feature("clans.wars")
def get_schedule(request: HttpRequest):
    """When the next war opens, and which one was published last."""
    return selectors.get_schedule()


@router.get("/current", response={200: WarOut, **_errors(404)}, auth=None)
@require_feature("clans.wars")
def get_current_war(request: HttpRequest):
    return selectors.get_current_war(viewer_of(request))


@router.post(
    "/current/registration",
    response={204: None, **_errors(401, 403, 404, 409)},
    auth=onboarded_auth,
)
@require_feature("clans.wars")
def register(request: HttpRequest):
    """Enter the caller's clan into this week's war."""
    registration_services.register_clan(request.auth)
    return Status(204, None)


@router.delete(
    "/current/registration",
    response={204: None, **_errors(401, 403, 404, 409)},
    auth=onboarded_auth,
)
@require_feature("clans.wars")
def withdraw(request: HttpRequest):
    registration_services.withdraw_clan(request.auth)
    return Status(204, None)


@router.get(
    "/current/entries", response={200: list[WarEntryOut], **_errors(401, 404)}, auth=onboarded_auth
)
@require_feature("clans.wars")
def list_entries(request: HttpRequest, response: HttpResponse):
    """The clan's entries for those who choose its lineup; everybody else sees their own."""
    response["Cache-Control"] = "no-store"
    return selectors.list_entries(request.auth)


@router.post(
    "/current/entries",
    response={204: None, **_errors(401, 403, 404, 409, 422)},
    auth=onboarded_auth,
)
@require_feature("clans.wars")
def enter_war(request: HttpRequest, payload: WarEntryIn):
    """Submit a drawing. It stays sealed until the results are published."""
    entry_services.enter_war(request.auth, **payload.model_dump())
    return Status(204, None)


@router.delete(
    "/current/entries/mine",
    response={204: None, **_errors(401, 403, 404, 409)},
    auth=onboarded_auth,
)
@require_feature("clans.wars")
def withdraw_entry(request: HttpRequest):
    """Take the caller's entry back. Its post becomes theirs alone."""
    entry_services.withdraw_own_entry(request.auth)
    return Status(204, None)


@router.put(
    "/current/lineup",
    response={204: None, **_errors(401, 403, 404, 409, 422)},
    auth=onboarded_auth,
)
@require_feature("clans.wars")
def set_lineup(request: HttpRequest, payload: WarLineupIn):
    """Choose the clan's one to three drawings, in the order of their duels."""
    entry_services.set_lineup(request.auth, payload.entry_ids)
    return Status(204, None)


@router.get(
    "/current/ballot",
    response={200: BallotOut, **_errors(401, 403, 404, 409, 422)},
    auth=onboarded_auth,
)
@require_feature("clans.wars")
def get_ballot(
    request: HttpRequest,
    response: HttpResponse,
    skip: Annotated[str, Query(max_length=2000)] = "",
):
    """The next duel the caller can vote on, without the ones in `skip` (ids with commas)."""
    response["Cache-Control"] = "no-store"
    return ballot.next_duel(request.auth, skip)


@router.post(
    "/duels/{duel_id}/vote",
    response={201: None, **_errors(401, 403, 404, 409, 422, 429)},
    auth=onboarded_auth,
    throttle=[VoteThrottle("60/m")],
)
@require_feature("clans.wars")
def vote(request: HttpRequest, duel_id: UUID, payload: VoteIn):
    """Vote once, for good. The answer says nothing about the score."""
    ip_hash = hash_ip(BaseThrottle().get_ident(request) or "")
    vote_services.cast_vote(request.auth, duel_id, payload.choice, ip_hash=ip_hash)
    return Status(201, None)


@router.get("/leaderboard", response={200: WarLeaderboardOut, **_errors(404, 422)}, auth=None)
@require_feature("clans.wars")
def get_leaderboard(request: HttpRequest, season: int | None = None):
    """The table of a season, by default the newest one."""
    return result_selectors.get_leaderboard(season, viewer_of(request))


@router.get("/{war_id}/results", response={200: WarResultsOut, **_errors(404)}, auth=None)
@require_feature("clans.wars")
def get_results(request: HttpRequest, war_id: int):
    """Who drew what, the votes and the winners. 404 until the war is published."""
    return result_selectors.get_results(war_id, viewer_of(request))


# Last: its path would also match the fixed ones above.
@router.get("/{war_id}", response={200: WarOut, **_errors(404)}, auth=None)
@require_feature("clans.wars")
def get_war(request: HttpRequest, war_id: int):
    return selectors.get_war(war_id, viewer_of(request))
