from ninja import Router, Status

from apps.flags.decorators import require_feature
from common.auth import onboarded_auth
from common.errors import ErrorOut

from .clan_report_services import report_clan
from .report_services import report_post
from .schemas import ClanReportIn, ReportIn, ReportOut

router = Router(tags=["moderation"], auth=onboarded_auth)


@router.post(
    "/reports",
    response={
        201: ReportOut,
        400: ErrorOut,
        401: ErrorOut,
        403: ErrorOut,
        404: ErrorOut,
        409: ErrorOut,
        422: ErrorOut,
        429: ErrorOut,
    },
)
def create_report(request, payload: ReportIn):
    """Report a post. Enough trusted reports hold it from The Apex until an admin decides."""
    return Status(201, report_post(request.auth, payload))


@router.post(
    "/clan-reports",
    response={
        201: ReportOut,
        400: ErrorOut,
        401: ErrorOut,
        403: ErrorOut,
        404: ErrorOut,
        409: ErrorOut,
        422: ErrorOut,
        429: ErrorOut,
    },
)
@require_feature("clans")
def create_clan_report(request, payload: ClanReportIn):
    """Report a clan. Nothing happens to it until an admin decides."""
    report = report_clan(request.auth, payload.clan_slug, reason=payload.reason, note=payload.note)
    return Status(201, report)
