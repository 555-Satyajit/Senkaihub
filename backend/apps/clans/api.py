from typing import Annotated
from uuid import UUID

from django.http import HttpRequest
from ninja import Query, Router, Status

from apps.clans import (
    application_services,
    focuses,
    invite_services,
    membership_services,
    post_selectors,
    post_services,
    role_services,
    selectors,
    services,
    vault_selectors,
    vault_services,
)
from apps.clans.schemas import (
    ClanApplicationPageOut,
    ClanBanIn,
    ClanBanOut,
    ClanCreateIn,
    ClanDetailOut,
    ClanDisbandIn,
    ClanEventPageOut,
    ClanFocusOut,
    ClanInviteIn,
    ClanInviteOut,
    ClanInvitePreviewOut,
    ClanJoinIn,
    ClanJoinOut,
    ClanMemberOut,
    ClanPageOut,
    ClanRoleIn,
    ClanTransferIn,
    ClanUpdateIn,
    ClanVaultIn,
    ClanVaultOut,
    DirectorySort,
    FocusSlug,
    MyClanOut,
)
from apps.flags.decorators import require_feature
from apps.posts.schemas import FeedPostOut, VaultPostsOut
from apps.wars import result_selectors
from apps.wars.schemas import ClanWarPageOut
from common.auth import onboarded_auth, viewer_of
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
    focus: FocusSlug | None = None,
    sort: DirectorySort = "newest",
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
):
    """The directory of active clans."""
    return selectors.list_clans(q=q, focus=focus, sort=sort, cursor=cursor, limit=limit)


# Fixed paths come before /{slug}; services.RESERVED_SLUGS keeps clans from taking them.
@router.get("/focuses", response={200: list[ClanFocusOut], **_errors()}, auth=None)
@require_feature("clans")
def list_focuses(request: HttpRequest):
    """The focus tags a clan can choose from, in the admins' order."""
    return focuses.active_focuses()


@router.get("/me", response={200: MyClanOut, **_errors(401)}, auth=onboarded_auth)
@require_feature("clans")
def my_clan(request: HttpRequest):
    """The caller's clan, if any, and their pending applications."""
    return selectors.my_clan(request.auth)


@router.get("/invites/{code}", response={200: ClanInvitePreviewOut, **_errors(404)}, auth=None)
@require_feature("clans")
def get_invite(request: HttpRequest, code: str):
    """What an invite is for and whether it still works."""
    return selectors.invite_preview(code, viewer_of(request))


@router.post(
    "/invites/{code}/accept",
    response={200: ClanDetailOut, **_errors(401, 403, 404, 409, 410)},
    auth=onboarded_auth,
)
@require_feature("clans")
def accept_invite(request: HttpRequest, code: str):
    """Join by invite, whatever the clan's join policy."""
    clan = invite_services.accept_invite(request.auth, code)
    return selectors.clan_detail(clan.slug, request.auth)


@router.post(
    "/invites/{code}/decline",
    response={204: None, **_errors(401, 403, 404, 410)},
    auth=onboarded_auth,
)
@require_feature("clans")
def decline_invite(request: HttpRequest, code: str):
    invite_services.decline_invite(request.auth, code)
    return Status(204, None)


@router.get("/{slug}", response={200: ClanDetailOut, **_errors(404)}, auth=None)
@require_feature("clans")
def get_clan(request: HttpRequest, slug: str):
    return selectors.clan_detail(slug, viewer_of(request))


@router.get("/{slug}/members", response={200: list[ClanMemberOut], **_errors(404)}, auth=None)
@require_feature("clans")
def list_members(request: HttpRequest, slug: str):
    return selectors.clan_members(slug, viewer_of(request))


@router.get("/{slug}/wars", response={200: ClanWarPageOut, **_errors(404)}, auth=None)
@require_feature("clans")
@require_feature("clans.wars")
def list_wars(request: HttpRequest, slug: str, cursor: str | None = None):
    """The clan's record and its published wars, newest first."""
    return result_selectors.get_clan_history(slug, viewer_of(request), cursor)


@router.patch(
    "/{slug}",
    response={200: ClanDetailOut, **_errors(401, 403, 404, 409, 422)},
    auth=onboarded_auth,
)
@require_feature("clans")
def update_clan(request: HttpRequest, slug: str, payload: ClanUpdateIn):
    services.update_clan(request.auth, slug, **payload.model_dump(exclude_unset=True))
    return selectors.clan_detail(slug, request.auth)


@router.post(
    "/{slug}/join",
    response={200: ClanJoinOut, 201: ClanJoinOut, **_errors(401, 403, 404, 409, 422, 429)},
    auth=onboarded_auth,
)
@require_feature("clans")
def join_clan(request: HttpRequest, slug: str, payload: ClanJoinIn):
    """Join an open clan (200), or apply to one that reviews applicants (201)."""
    status = application_services.join_clan(request.auth, slug, message=payload.message)
    return Status(200 if status == "joined" else 201, {"status": status})


@router.delete(
    "/{slug}/application", response={204: None, **_errors(401, 403, 404)}, auth=onboarded_auth
)
@require_feature("clans")
def cancel_application(request: HttpRequest, slug: str):
    """Withdraw the caller's own pending application."""
    application_services.cancel_application(request.auth, slug)
    return Status(204, None)


@router.post(
    "/{slug}/leave", response={204: None, **_errors(401, 403, 404, 409)}, auth=onboarded_auth
)
@require_feature("clans")
def leave_clan(request: HttpRequest, slug: str):
    """Leave the clan, a suspended one too unless you lead it. The last one out disbands it."""
    membership_services.leave_clan(request.auth, slug)
    return Status(204, None)


@router.get(
    "/{slug}/applications",
    response={200: ClanApplicationPageOut, **_errors(401, 403, 404)},
    auth=onboarded_auth,
)
@require_feature("clans")
def list_applications(request: HttpRequest, slug: str, cursor: str | None = None):
    """Open applications, oldest first, for members who may review them."""
    return selectors.list_applications(slug, request.auth, cursor)


@router.post(
    "/{slug}/applications/{application_id}/accept",
    response={200: ClanMemberOut, **_errors(401, 403, 404, 409)},
    auth=onboarded_auth,
)
@require_feature("clans")
def accept_application(request: HttpRequest, slug: str, application_id: int):
    membership = application_services.accept_application(request.auth, slug, application_id)
    return selectors.member_out(membership, membership.clan)


@router.post(
    "/{slug}/applications/{application_id}/reject",
    response={204: None, **_errors(401, 403, 404, 409)},
    auth=onboarded_auth,
)
@require_feature("clans")
def reject_application(request: HttpRequest, slug: str, application_id: int):
    application_services.reject_application(request.auth, slug, application_id)
    return Status(204, None)


@router.patch(
    "/{slug}/members/{username}",
    response={200: ClanMemberOut, **_errors(401, 403, 404, 409, 422)},
    auth=onboarded_auth,
)
@require_feature("clans")
def change_role(request: HttpRequest, slug: str, username: str, payload: ClanRoleIn):
    membership = role_services.change_role(request.auth, slug, username, payload.role)
    return selectors.member_out(membership, membership.clan)


@router.delete(
    "/{slug}/members/{username}",
    response={204: None, **_errors(401, 403, 404)},
    auth=onboarded_auth,
)
@require_feature("clans")
def kick_member(request: HttpRequest, slug: str, username: str):
    role_services.kick_member(request.auth, slug, username)
    return Status(204, None)


@router.get(
    "/{slug}/bans",
    response={200: list[ClanBanOut], **_errors(401, 403, 404)},
    auth=onboarded_auth,
)
@require_feature("clans")
def list_bans(request: HttpRequest, slug: str):
    return selectors.list_bans(slug, request.auth)


@router.post(
    "/{slug}/bans",
    response={201: ClanBanOut, **_errors(401, 403, 404, 409, 422)},
    auth=onboarded_auth,
)
@require_feature("clans")
def ban_user(request: HttpRequest, slug: str, payload: ClanBanIn):
    """Ban someone, member or not. A current member is removed."""
    ban = role_services.ban_user(request.auth, slug, payload.username, reason=payload.reason)
    return Status(201, selectors.ban_out(ban))


@router.delete(
    "/{slug}/bans/{username}",
    response={204: None, **_errors(401, 403, 404)},
    auth=onboarded_auth,
)
@require_feature("clans")
def unban_user(request: HttpRequest, slug: str, username: str):
    role_services.unban_user(request.auth, slug, username)
    return Status(204, None)


@router.post(
    "/{slug}/transfer",
    response={200: ClanDetailOut, **_errors(401, 403, 404, 422)},
    auth=onboarded_auth,
)
@require_feature("clans")
def transfer_leadership(request: HttpRequest, slug: str, payload: ClanTransferIn):
    role_services.transfer_leadership(request.auth, slug, payload.username)
    return selectors.clan_detail(slug, request.auth)


@router.delete("/{slug}", response={204: None, **_errors(401, 403, 404, 422)}, auth=onboarded_auth)
@require_feature("clans")
def disband_clan(request: HttpRequest, slug: str, payload: ClanDisbandIn):
    """Close the clan for good. `confirm_name` has to match its name."""
    role_services.disband(request.auth, slug, confirm_name=payload.confirm_name)
    return Status(204, None)


@router.get(
    "/{slug}/events",
    response={200: ClanEventPageOut, **_errors(401, 403, 404)},
    auth=onboarded_auth,
)
@require_feature("clans")
def list_events(request: HttpRequest, slug: str, cursor: str | None = None):
    """What happened in the clan, newest first, for members with `view_events`."""
    return selectors.list_events(slug, request.auth, cursor)


@router.get(
    "/{slug}/invites",
    response={200: list[ClanInviteOut], **_errors(401, 403, 404)},
    auth=onboarded_auth,
)
@require_feature("clans")
def list_invites(request: HttpRequest, slug: str):
    return selectors.list_invites(slug, request.auth)


@router.post(
    "/{slug}/invites",
    response={201: ClanInviteOut, **_errors(401, 403, 404, 409, 422, 429)},
    auth=onboarded_auth,
)
@require_feature("clans")
def create_invite(request: HttpRequest, slug: str, payload: ClanInviteIn):
    """Invite one person by username, or make a link."""
    if payload.username is not None:
        invite = invite_services.invite_user(request.auth, slug, payload.username)
    else:
        invite = invite_services.create_invite_link(
            request.auth, slug, expires_in_days=payload.expires_in_days, max_uses=payload.max_uses
        )
    return Status(201, selectors.invite_out(invite))


@router.delete(
    "/{slug}/invites/{invite_id}",
    response={204: None, **_errors(401, 403, 404)},
    auth=onboarded_auth,
)
@require_feature("clans")
def revoke_invite(request: HttpRequest, slug: str, invite_id: int):
    invite_services.revoke_invite(request.auth, slug, invite_id)
    return Status(204, None)


@router.get("/{slug}/pinned", response={200: list[FeedPostOut], **_errors(404)}, auth=None)
@require_feature("clans")
def list_pinned_posts(request: HttpRequest, slug: str):
    """Up to three pinned posts the caller may see, newest pin first."""
    return post_selectors.pinned_posts(slug, viewer_of(request))


@router.put(
    "/{slug}/posts/{public_id}/pin",
    response={204: None, **_errors(401, 403, 404, 409)},
    auth=onboarded_auth,
)
@require_feature("clans")
def pin_post(request: HttpRequest, slug: str, public_id: UUID):
    post_services.pin_post(request.auth, slug, public_id)
    return Status(204, None)


@router.delete(
    "/{slug}/posts/{public_id}/pin",
    response={204: None, **_errors(401, 403, 404, 409)},
    auth=onboarded_auth,
)
@require_feature("clans")
def unpin_post(request: HttpRequest, slug: str, public_id: UUID):
    post_services.unpin_post(request.auth, slug, public_id)
    return Status(204, None)


@router.delete(
    "/{slug}/posts/{public_id}",
    response={204: None, **_errors(401, 403, 404, 409)},
    auth=onboarded_auth,
)
@require_feature("clans")
def remove_post(request: HttpRequest, slug: str, public_id: UUID):
    """Take a post out of the clan. It isn't deleted, and never becomes public by this."""
    post_services.remove_post(request.auth, slug, public_id)
    return Status(204, None)


@router.get(
    "/{slug}/vaults",
    response={200: list[ClanVaultOut], **_errors(401, 404)},
    auth=onboarded_auth,
)
@require_feature("clans.vaults")
def list_vaults(request: HttpRequest, slug: str):
    """The clan's open spoiler vaults, for its members. Everybody else gets a 404."""
    return vault_selectors.list_vaults(slug, request.auth)


@router.post(
    "/{slug}/vaults",
    response={201: ClanVaultOut, **_errors(401, 403, 404, 409, 422)},
    auth=onboarded_auth,
)
@require_feature("clans.vaults")
def create_vault(request: HttpRequest, slug: str, payload: ClanVaultIn):
    vault = vault_services.create_vault(request.auth, slug, payload.series_id)
    return Status(201, vault_selectors.vault_out(vault, request.auth))


@router.delete(
    "/{slug}/vaults/{vault_id}",
    response={204: None, **_errors(401, 403, 404)},
    auth=onboarded_auth,
)
@require_feature("clans.vaults")
def archive_vault(request: HttpRequest, slug: str, vault_id: int):
    """Close the vault for good. Its posts are kept, for their authors only."""
    vault_services.archive_vault(request.auth, slug, vault_id)
    return Status(204, None)


@router.get(
    "/{slug}/vaults/{vault_id}/posts",
    response={200: VaultPostsOut, **_errors(401, 404)},
    auth=onboarded_auth,
)
@require_feature("clans.vaults")
def list_vault_posts(request: HttpRequest, slug: str, vault_id: int, cursor: str | None = None):
    """The posts the caller has unlocked, newest first. Of the others only a count per unit."""
    return vault_selectors.vault_posts(slug, vault_id, request.auth, cursor)
