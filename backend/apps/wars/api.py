from django.http import HttpRequest
from ninja import Router, Status

from apps.flags.decorators import require_feature
from apps.wars import registration_services, selectors
from apps.wars.schemas import WarOut, WarScheduleOut
from common.auth import onboarded_auth
from common.errors import ErrorOut

router = Router(tags=["wars"])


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
    return selectors.get_current_war(request.user)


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


# Last: its path would also match the fixed ones above.
@router.get("/{war_id}", response={200: WarOut, **_errors(404)}, auth=None)
@require_feature("clans.wars")
def get_war(request: HttpRequest, war_id: int):
    return selectors.get_war(war_id, request.user)
