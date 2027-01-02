from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import Router, Status

from apps.exports import selectors, services
from apps.exports.schemas import DataExportOut, DownloadOut
from common.auth import onboarded_auth
from common.errors import ErrorOut

router = Router(tags=["exports"], auth=onboarded_auth)


@router.get("/latest", response={200: DataExportOut | None, 401: ErrorOut, 403: ErrorOut})
def get_latest_export(request: HttpRequest):
    return selectors.latest_export(request.auth)


@router.post(
    "/",
    response={201: DataExportOut, **dict.fromkeys((401, 403, 409, 429, 503), ErrorOut)},
)
def request_export(request: HttpRequest):
    """Start building a ZIP of the caller's own data. The bell says when it is ready."""
    services.request_export(request.auth)
    return Status(201, selectors.latest_export(request.auth))


@router.get(
    "/{export_id}/link",
    response={200: DownloadOut, **dict.fromkeys((401, 403, 404), ErrorOut)},
)
def get_download_link(request: HttpRequest, response: HttpResponse, export_id: UUID):
    response["Cache-Control"] = "no-store"
    return {"url": selectors.download_link(request.auth, export_id)}
