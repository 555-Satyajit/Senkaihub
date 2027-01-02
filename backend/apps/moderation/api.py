from ninja import Router, Status

from apps.flags.decorators import require_feature
from common.auth import onboarded_auth
from common.errors import ErrorOut

from .clan_report_services import report_clan
from .member_report_services import report_comment, report_person
from .report_services import report_post
from .schemas import ClanReportIn, CommentReportIn, PersonReportIn, ReportIn, ReportOut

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


@router.post(
    "/person-reports",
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
def create_person_report(request, payload: PersonReportIn):
    """Report somebody. Nothing happens to them until an admin decides, and they aren't told."""
    report = report_person(request.auth, payload.username, reason=payload.reason, note=payload.note)
    return Status(201, report)


@router.post(
    "/comment-reports",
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
def create_comment_report(request, payload: CommentReportIn):
    """Report a comment. The report keeps its text, even if it is edited or deleted later."""
    report = report_comment(
        request.auth, payload.comment_id, reason=payload.reason, note=payload.note
    )
    return Status(201, report)
