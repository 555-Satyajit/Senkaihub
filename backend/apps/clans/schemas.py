from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from ninja import Field, Schema
from pydantic import model_validator

from apps.tracker.schemas import SeriesOut

# Which ones exist is up to the admins (apps.clans.focuses); this only bounds the request.
FocusSlug = Annotated[str, Field(max_length=40, pattern=r"^[-a-zA-Z0-9_]+$")]
JoinPolicy = Literal["open", "approval", "invite"]
Role = Literal["leader", "co_leader", "officer", "member"]
DirectorySort = Literal["newest", "members"]

# Real limits are checked after cleaning (apps.clans.text); these only bound the request.
ShortText = Annotated[str, Field(max_length=500)]
LongText = Annotated[str, Field(max_length=5000)]


class ClanFocusOut(Schema):
    slug: str
    name: str


class ClanMiniOut(Schema):
    slug: str
    name: str
    tag: str
    crest_url: str


class ClanCardOut(ClanMiniOut):
    motto: str
    focus: ClanFocusOut
    join_policy: JoinPolicy
    banner_url: str
    member_count: int
    max_members: int
    # In the running season of clan wars; null for a clan without a result in it.
    season_vp: int | None
    season_rank: int | None


class ClanAwardOut(Schema):
    season: int
    rank: int  # 1 to 3


class ClanPersonOut(Schema):
    username: str
    display_name: str
    avatar_url: str


class ClanViewerOut(Schema):
    """What the person asking is in this clan. The only source for which controls to show."""

    role: Role | None
    permissions: list[str]
    has_pending_application: bool


class ClanDetailOut(ClanCardOut):
    description: str
    role_titles: dict[Role, str]
    created_at: datetime
    is_suspended: bool  # hidden from outsiders and read-only for members
    # Null only after the leader's account was deleted.
    leader: ClanPersonOut | None
    awards: list[ClanAwardOut]  # from finished seasons of clan wars, newest first
    viewer: ClanViewerOut


class ClanMemberOut(ClanPersonOut):
    role: Role
    title: str
    joined_at: datetime
    # Only for the member themselves and for those who may mute; null for everyone else.
    muted_until: datetime | None = None


class ClanPageOut(Schema):
    items: list[ClanCardOut]
    next_cursor: str | None


class MyApplicationOut(Schema):
    clan: ClanMiniOut
    created_at: datetime


class MyClanOut(Schema):
    clan: ClanDetailOut | None
    pending_applications: list[MyApplicationOut]


class ClanCreateIn(Schema):
    name: ShortText
    tag: ShortText
    motto: ShortText = ""
    description: LongText = ""
    focus: FocusSlug | None = None  # null: the default one
    join_policy: JoinPolicy = "approval"
    role_titles: dict[Role, ShortText] = {}
    crest_upload_id: UUID | None = None
    banner_upload_id: UUID | None = None


class ClanUpdateIn(Schema):
    # Fields are optional but not nullable: an explicit null is a 422, not a 500.
    # There is no slug or tag: those never change.
    name: ShortText = None
    motto: ShortText = None
    description: LongText = None
    focus: FocusSlug = None
    join_policy: JoinPolicy = None
    role_titles: dict[Role, ShortText] = None
    # The exception: null removes the image.
    crest_upload_id: UUID | None = None
    banner_upload_id: UUID | None = None


class ClanJoinIn(Schema):
    """`message` is for clans that review applicants; open clans ignore it."""

    message: LongText = ""


class ClanJoinOut(Schema):
    status: Literal["joined", "pending"]


class ClanApplicationOut(Schema):
    id: int
    user: ClanPersonOut
    message: str
    created_at: datetime


class ClanApplicationPageOut(Schema):
    items: list[ClanApplicationOut]
    next_cursor: str | None


class ClanRoleIn(Schema):
    role: ShortText  # a wrong one is the service's `invalid_role`, not a 422


class ClanBanIn(Schema):
    username: ShortText
    reason: ShortText = ""


class ClanBanOut(Schema):
    user: ClanPersonOut
    reason: str
    banned_by: str | None
    created_at: datetime


class ClanTransferIn(Schema):
    username: ShortText


class ClanDisbandIn(Schema):
    confirm_name: ShortText


class ClanInviteIn(Schema):
    """Either `username`, or both of the others for a link that anyone can use."""

    username: ShortText | None = None
    expires_in_days: Literal[1, 7, 30] | None = None
    max_uses: Annotated[int, Field(ge=1, le=50)] | None = None

    @model_validator(mode="after")
    def one_kind(self):
        link = (self.expires_in_days is not None, self.max_uses is not None)
        if any(link) if self.username is not None else not all(link):
            raise ValueError("Send either username, or expires_in_days and max_uses.")
        return self


class ClanInviteOut(Schema):
    id: int
    code: str
    invitee: ClanPersonOut | None  # null for a link that anyone can use
    created_by: str | None
    expires_at: datetime
    max_uses: int
    uses: int


class ClanInvitePreviewOut(Schema):
    clan: ClanCardOut
    valid: bool  # false once it expired, was used up or was withdrawn
    is_direct: bool  # meant for one person
    for_you: bool | None  # null when it is for one person and nobody is signed in


EventKind = Literal[
    "created",
    "updated",
    "joined",
    "left",
    "kicked",
    "banned",
    "unbanned",
    "role_changed",
    "leader_changed",
    "application_accepted",
    "application_rejected",
    "disbanded",
    "post_pinned",
    "post_unpinned",
    "post_removed",
    "suspended",
    "unsuspended",
    "name_reset",
    "images_cleared",
    "invite_created",
    "invite_revoked",
]


class ClanEventOut(Schema):
    id: int
    kind: EventKind
    # Null for the system, an admin, or a deleted account.
    actor: str | None
    target: str | None
    role: Role | None  # role_changed: the new role
    fields: list[str]  # updated: what was edited
    reason: str | None  # "inactive" or "account_deleted"
    was_declined: bool  # invite_revoked: by the person invited
    created_at: datetime


class ClanEventPageOut(Schema):
    items: list[ClanEventOut]
    next_cursor: str | None


class ClanVaultIn(Schema):
    series_id: int


class ClanVaultOut(Schema):
    id: int
    series: SeriesOut
    my_unit: int  # the caller's progress; 0 without any
    unlocked_count: int  # includes the caller's own posts
    locked_count: int


class LockedPostsOut(Schema):
    """All that is said about locked posts: how many open after this episode or chapter."""

    unlock_unit: int
    count: int
