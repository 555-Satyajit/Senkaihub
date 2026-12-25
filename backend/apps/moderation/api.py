from ninja import Router, Status

from common.auth import onboarded_auth
from common.errors import ErrorOut

from .report_services import report_post
from .schemas import ReportIn, ReportOut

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
