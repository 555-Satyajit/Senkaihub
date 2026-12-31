from typing import Annotated

from django.http import HttpRequest
from ninja import Query, Router, Status
from ninja.security import django_auth

from apps.clans import selectors, services
from apps.clans.schemas import (
    ClanCreateIn,
    ClanDetailOut,
    ClanMemberOut,
    ClanPageOut,
    ClanUpdateIn,
    DirectorySort,
    Focus,
    MyClanOut,
)
from apps.flags.decorators import require_feature
from common.auth import onboarded_auth
from common.errors import ErrorOut

router = Router(tags=["clans"])


def _errors(*statuses: int) -> dict[int, type[ErrorOut]]:
    # 400 also covers FEATURE_DISABLED, which every clan endpoint can answer.
    return dict.fromkeys((400, *statuses), ErrorOut)


@router.post(
    "/",
    response={201: ClanDetailOut, **_errors(401, 403, 409, 422, 429)},
    auth=onboarded_auth,
)
@require_feature("clans")
@require_feature("clans.create")
def create_clan(request: HttpRequest, payload: ClanCreateIn):
    """Create a clan with the caller as its leader."""
    clan = services.create_clan(request.auth, **payload.model_dump())
    return Status(201, selectors.clan_detail(clan.slug, request.auth))


@router.get("/", response={200: ClanPageOut, **_errors(422)}, auth=None)
@require_feature("clans")
def list_clans(
    request: HttpRequest,
    q: Annotated[str, Query(max_length=100)] = "",
    focus: Focus | None = None,
    sort: DirectorySort = "newest",
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
):
    """The directory of active clans."""
    return selectors.list_clans(q=q, focus=focus, sort=sort, cursor=cursor, limit=limit)


# Fixed paths come before /{slug}; services.RESERVED_SLUGS keeps clans from taking them.
@router.get("/me", response={200: MyClanOut, **_errors(401)}, auth=django_auth)
@require_feature("clans")
def my_clan(request: HttpRequest):
    """The caller's clan, if any, and their pending applications."""
    return selectors.my_clan(request.auth)


@router.get("/{slug}", response={200: ClanDetailOut, **_errors(404)}, auth=None)
@require_feature("clans")
def get_clan(request: HttpRequest, slug: str):
    return selectors.clan_detail(slug, request.user)


@router.get("/{slug}/members", response={200: list[ClanMemberOut], **_errors(404)}, auth=None)
@require_feature("clans")
def list_members(request: HttpRequest, slug: str):
    return selectors.clan_members(slug, request.user)


@router.patch(
    "/{slug}",
    response={200: ClanDetailOut, **_errors(401, 403, 404, 409, 422)},
    auth=onboarded_auth,
)
@require_feature("clans")
def update_clan(request: HttpRequest, slug: str, payload: ClanUpdateIn):
    services.update_clan(request.auth, slug, **payload.model_dump(exclude_unset=True))
    return selectors.clan_detail(slug, request.auth)
