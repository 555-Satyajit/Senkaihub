from typing import Annotated

from django.http import HttpRequest
from ninja import Query, Router, Status
from ninja.security import django_auth

from apps.tracker import selectors, services
from apps.tracker.schemas import ProgressIn, ProgressOut, SeriesKindName, SeriesPageOut
from common.auth import onboarded_auth
from common.errors import ErrorOut

router = Router(tags=["tracker"])


@router.get("/series", response={200: SeriesPageOut, 400: ErrorOut, 422: ErrorOut}, auth=None)
def search_series(
    request: HttpRequest,
    q: Annotated[str, Query(max_length=100)] = "",
    kind: SeriesKindName | None = None,
    cursor: str | None = None,
):
    """Series by title: exact matches first, then titles that start with `q`."""
    return selectors.search_series(q=q, kind=kind, cursor=cursor)


@router.get("/me/progress", response={200: list[ProgressOut], 401: ErrorOut}, auth=django_auth)
def my_progress(request: HttpRequest):
    """The caller's own list. Nobody else's progress is ever shown."""
    return selectors.progress_of(request.auth)


@router.put(
    "/me/progress/{series_id}",
    response={200: ProgressOut, **dict.fromkeys((400, 401, 403, 404, 422), ErrorOut)},
    auth=onboarded_auth,
)
def set_progress(request: HttpRequest, series_id: int, payload: ProgressIn):
    """Save the last episode or chapter finished. It may go down."""
    return services.set_progress(request.auth, series_id, payload.unit)


@router.delete(
    "/me/progress/{series_id}",
    response={204: None, **dict.fromkeys((401, 403, 404), ErrorOut)},
    auth=onboarded_auth,
)
def delete_progress(request: HttpRequest, series_id: int):
    services.delete_progress(request.auth, series_id)
    return Status(204, None)
