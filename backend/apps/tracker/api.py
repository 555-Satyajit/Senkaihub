from typing import Annotated

from django.http import HttpRequest
from ninja import File, Form, Query, Router, Status, UploadedFile

from apps.tracker import import_services, selectors, services
from apps.tracker.list_files import Columns
from apps.tracker.schemas import (
    ListColumnsIn,
    ListImportIn,
    ListImportOut,
    ListReadOut,
    ProgressIn,
    ProgressOut,
    SeriesDetailOut,
    SeriesKindName,
    SeriesPageOut,
)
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


@router.get("/series/{series_id}", response={200: SeriesDetailOut, 404: ErrorOut}, auth=None)
def series_detail(request: HttpRequest, series_id: int):
    """Full catalogue record for one series: synopsis, banner, trailer, and linked seasons."""
    detail = selectors.get_series_detail(series_id)
    series = detail["series"]
    return {
        "id": series.pk,
        "title": series.title,
        "title_native": series.title_native,
        "kind": series.kind,
        "subtype": series.subtype,
        "status": series.status,
        "genres": series.genres,
        "popularity_rank": series.popularity_rank,
        "poster_url": series.poster_url,
        "blur_data_url": series.blur_data_url,
        "accent_color": series.accent_color,
        "total_units": series.total_units,
        "total_confirmed": series.total_confirmed,
        "synopsis": series.synopsis,
        "start_date": series.start_date,
        "banner_url": series.banner_url,
        "youtube_trailer_id": series.youtube_trailer_id,
        "seasons": detail["seasons"],
        "relations": detail["relations"],
    }


@router.get("/me/progress", response={200: list[ProgressOut], 401: ErrorOut}, auth=onboarded_auth)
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


@router.post(
    "/me/import/read",
    response={200: ListReadOut, **dict.fromkeys((400, 401, 403, 413, 422, 429), ErrorOut)},
    auth=onboarded_auth,
)
def read_import(request: HttpRequest, file: File[UploadedFile], options: Form[ListColumnsIn]):
    """What a list file holds and which series it means. The file isn't kept, nothing is saved."""
    chosen = Columns(title=options.title, unit=options.unit, kind=options.kind)
    return import_services.read_import(
        request.auth,
        file,
        columns=None if chosen == Columns() else chosen,
        default_kind=options.default_kind,
    )


@router.post(
    "/me/import",
    response={200: ListImportOut, **dict.fromkeys((400, 401, 403, 404, 422, 429), ErrorOut)},
    auth=onboarded_auth,
)
def apply_import(request: HttpRequest, payload: ListImportIn):
    """Raise progress to what the caller picked from a list. A dry run only counts."""
    entries = [(entry.series_id, entry.unit) for entry in payload.entries]
    return import_services.apply_import(request.auth, entries, dry_run=payload.dry_run)
