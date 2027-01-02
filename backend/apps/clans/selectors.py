from datetime import datetime, timedelta

from django.conf import settings
from django.db.models import Case, F, IntegerField, Q, QuerySet, Value, When
from django.utils import timezone

from apps.clans import access
from apps.clans.models import (
    Clan,
    ClanApplication,
    ClanBan,
    ClanEvent,
    ClanInvite,
    ClanMembership,
    ClanRole,
)
from apps.clans.permissions import ROLE_ORDER, has_permission, permissions_for
from apps.users.visibility import not_hidden_q
from apps.wars import standings
from common.cursors import decode_count_cursor, decode_time_cursor, encode_cursor
from common.errors import RuleViolation


def membership_of(user) -> ClanMembership | None:
    """The user's place in their clan; None when they have no clan or are signed out."""
    if user is None or not user.is_authenticated:
        return None
    return ClanMembership.objects.select_related("clan").filter(user=user).first()


def application_deadline() -> datetime:
    """Pending applications created before this have expired, even if no job has said so yet."""
    return timezone.now() - timedelta(days=settings.CLAN_APPLICATION_TTL_DAYS)


def live_applications() -> QuerySet[ClanApplication]:
    """Pending applications that haven't expired."""
    return ClanApplication.objects.filter(
        status=ClanApplication.Status.PENDING, created_at__gt=application_deadline()
    )


def pending_applications_of(user) -> QuerySet[ClanApplication]:
    """What the user is waiting for. Clans suspended meanwhile are hidden and don't count."""
    return live_applications().filter(user=user, clan__status=Clan.Status.ACTIVE)


def _person(user) -> dict:
    return {
        "username": user.username,
        "display_name": user.display_name,
        "avatar_url": user.avatar_url,
    }


def _name(user) -> str | None:
    """None for somebody who is gone, or is hidden because they are about to be."""
    return user.username if user and user.deletion_requested_at is None else None


def clan_mini(clan: Clan) -> dict:
    return {"slug": clan.slug, "name": clan.name, "tag": clan.tag, "crest_url": clan.crest_url}


def clan_cards(clans: list[Clan]) -> list[dict]:
    """Cards with the clans' places in the war season, in one query for all of them."""
    places = standings.places_of([clan.pk for clan in clans])
    return [_clan_card(clan, places.get(clan.pk)) for clan in clans]


def _clan_card(clan: Clan, place: standings.Place | None) -> dict:
    return {
        **clan_mini(clan),
        "motto": clan.motto,
        "focus": {"slug": clan.focus.slug, "name": clan.focus.name},
        "join_policy": clan.join_policy,
        "banner_url": clan.banner_url,
        "member_count": clan.member_count,
        "max_members": settings.CLAN_MAX_MEMBERS,
        "season_vp": place.vp if place else None,
        "season_rank": place.rank if place else None,
    }


def _viewer(clan: Clan, membership: ClanMembership | None, viewer) -> dict:
    if membership is not None:
        # A suspended clan is read-only, so nobody is offered a control there.
        active = clan.status == Clan.Status.ACTIVE
        return {
            "role": membership.role,
            "permissions": permissions_for(membership.role) if active else [],
            "has_pending_application": False,
        }
    signed_in = viewer is not None and viewer.is_authenticated
    return {
        "role": None,
        "permissions": [],
        "has_pending_application": signed_in
        and live_applications().filter(clan=clan, user=viewer).exists(),
    }


def _detail(clan: Clan, membership: ClanMembership | None, viewer) -> dict:
    leader = (
        ClanMembership.objects.select_related("user")
        .filter(not_hidden_q(None, "user"), clan=clan, role=ClanRole.LEADER)
        .first()
    )
    return {
        **clan_cards([clan])[0],
        "description": clan.description,
        "role_titles": clan.role_titles,
        "created_at": clan.created_at,
        "is_suspended": clan.status == Clan.Status.SUSPENDED,
        # Only missing after the leader's account was deleted, until the clan gets a new one.
        "leader": _person(leader.user) if leader else None,
        "awards": standings.awards_of(clan.pk),
        "viewer": _viewer(clan, membership, viewer),
    }


def clan_detail(slug: str, viewer) -> dict:
    """A clan as `viewer` may see it."""
    clan, membership = access.visible_clan(slug, viewer)
    return _detail(clan, membership, viewer)


def my_clan(user) -> dict:
    """The user's clan, and the clans they are waiting to hear from."""
    membership = membership_of(user)
    pending = pending_applications_of(user).select_related("clan").order_by("created_at", "id")
    return {
        "clan": _detail(membership.clan, membership, user) if membership else None,
        "pending_applications": [
            {"clan": clan_mini(application.clan), "created_at": application.created_at}
            for application in pending
        ],
    }


def by_rank() -> Case:
    """Sorts memberships by role, the leader first."""
    return Case(
        *(When(role=role, then=Value(n)) for n, role in enumerate(ROLE_ORDER)),
        output_field=IntegerField(),
    )


def member_out(membership: ClanMembership, clan: Clan) -> dict:
    return {
        **_person(membership.user),
        "role": membership.role,
        "title": clan.role_titles.get(membership.role) or ClanRole(membership.role).label,
        "joined_at": membership.joined_at,
    }


def clan_members(slug: str, viewer) -> list[dict]:
    """Everyone in the clan: the leader first, then by role, then by who joined first.

    Without members whose account waits to be erased. They still have their seat.
    """
    clan, mine = access.visible_clan(slug, viewer)
    may_mute = mine is not None and has_permission(mine.role, "kick_members")
    members = (
        ClanMembership.objects.filter(not_hidden_q(None, "user"), clan=clan)
        .select_related("user")
        .order_by(by_rank(), "joined_at", "id")
    )
    return [
        {
            **member_out(membership, clan),
            "muted_until": access.active_mute(membership)
            if may_mute or membership == mine
            else None,
        }
        for membership in members
    ]


def list_clans(
    *, q: str = "", focus: str | None = None, sort: str = "newest", cursor: str | None, limit: int
) -> dict:
    """One page of the directory. Active clans only, in two queries whatever the page size."""
    clans = Clan.objects.select_related("focus").filter(status=Clan.Status.ACTIVE)
    q = q.replace("\x00", "").strip()  # Postgres refuses NUL characters
    if q:
        clans = clans.filter(Q(name__icontains=q) | Q(tag=q.upper()))
    if focus:
        clans = clans.filter(focus__slug=focus)

    field = "member_count" if sort == "members" else "created_at"
    if cursor:
        decode = decode_count_cursor if sort == "members" else decode_time_cursor
        value, last_id = decode(cursor, sort)
        clans = clans.filter(Q(**{f"{field}__lt": value}) | Q(**{field: value, "id__lt": last_id}))

    rows = list(clans.order_by(f"-{field}", "-id")[: limit + 1])
    page = rows[:limit]
    more = len(rows) > limit
    return {
        "items": clan_cards(page),
        "next_cursor": encode_cursor(sort, getattr(page[-1], field), page[-1].id) if more else None,
    }


APPLICATIONS_PER_PAGE = 20


def list_applications(slug: str, viewer, cursor: str | None = None) -> dict:
    """One page of the clan's open applications, oldest first."""
    clan, membership = access.visible_clan(slug, viewer)
    access.require_reviewer(membership)
    applications = live_applications().filter(not_hidden_q(None, "user"), clan=clan)
    if cursor:
        after, last_id = decode_time_cursor(cursor, "applications")
        applications = applications.filter(
            Q(created_at__gt=after) | Q(created_at=after, id__gt=last_id)
        )
    rows = list(
        applications.select_related("user").order_by("created_at", "id")[
            : APPLICATIONS_PER_PAGE + 1
        ]
    )
    page = rows[:APPLICATIONS_PER_PAGE]
    more = len(rows) > APPLICATIONS_PER_PAGE
    return {
        "items": [
            {
                "id": application.id,
                "user": _person(application.user),
                "message": application.message,
                "created_at": application.created_at,
            }
            for application in page
        ],
        "next_cursor": encode_cursor("applications", page[-1].created_at, page[-1].id)
        if more
        else None,
    }


def ban_out(ban: ClanBan) -> dict:
    return {
        "user": _person(ban.user),
        "reason": ban.reason,
        "banned_by": _name(ban.banned_by),
        "created_at": ban.created_at,
    }


def list_bans(slug: str, viewer) -> list[dict]:
    """Everyone banned from the clan, newest first."""
    clan, membership = access.visible_clan(slug, viewer)
    access.require_permission(membership, "kick_members")
    bans = ClanBan.objects.filter(not_hidden_q(None, "user"), clan=clan).select_related(
        "user", "banned_by"
    )
    return [ban_out(ban) for ban in bans.order_by("-created_at", "-id")]


def invite_not_found() -> RuleViolation:
    return RuleViolation("invite_not_found", "Invite not found.", status=404)


def open_invites() -> QuerySet[ClanInvite]:
    """Invites that still work. ClanInvite.is_open says the same about one."""
    return ClanInvite.objects.filter(
        revoked_at__isnull=True, expires_at__gt=timezone.now(), uses__lt=F("max_uses")
    )


def visible_invite(code: str, viewer) -> ClanInvite:
    """The invite, working or not, if `viewer` may see its clan."""
    if "\x00" in code:  # Postgres refuses NUL characters
        raise invite_not_found()
    invite = (
        ClanInvite.objects.select_related("clan", "created_by", "invitee").filter(code=code).first()
    )
    if invite is None or invite.clan.status == Clan.Status.DISBANDED:
        raise invite_not_found()
    if invite.clan.status == Clan.Status.SUSPENDED:
        membership = membership_of(viewer)
        if membership is None or membership.clan_id != invite.clan_id:
            raise invite_not_found()
    return invite


def invite_preview(code: str, viewer) -> dict:
    """What somebody who opens an invite sees before answering it."""
    invite = visible_invite(code, viewer)
    is_direct = invite.invitee_id is not None
    if not is_direct:
        for_you = True
    elif viewer.is_authenticated:
        for_you = invite.invitee_id == viewer.pk
    else:
        for_you = None
    return {
        "clan": clan_cards([invite.clan])[0],
        "valid": invite.is_open,
        "is_direct": is_direct,
        "for_you": for_you,
    }


def invite_out(invite: ClanInvite) -> dict:
    return {
        "id": invite.pk,
        "code": invite.code,
        "invitee": _person(invite.invitee) if invite.invitee else None,
        "created_by": _name(invite.created_by),
        "expires_at": invite.expires_at,
        "max_uses": invite.max_uses,
        "uses": invite.uses,
    }


def list_invites(slug: str, actor) -> list[dict]:
    """The clan's open invites, newest first, for members who may invite."""
    clan, membership = access.visible_clan(slug, actor)
    access.require_permission(membership, "invite")
    invites = (
        open_invites()
        .filter(not_hidden_q(None, "invitee"), clan=clan)
        .select_related("invitee", "created_by")
    )
    return [invite_out(invite) for invite in invites.order_by("-created_at", "-pk")]


EVENT_PAGE_SIZE = 20
# Done by admins, whose names are nobody's business.
STAFF_EVENTS = frozenset(
    {
        ClanEvent.Kind.SUSPENDED,
        ClanEvent.Kind.UNSUSPENDED,
        ClanEvent.Kind.NAME_RESET,
        ClanEvent.Kind.IMAGES_CLEARED,
    }
)


def _event_out(event: ClanEvent) -> dict:
    """Only what the log shows; `details` itself stays private (it names posts, for one)."""
    actor = None if event.kind in STAFF_EVENTS else event.actor
    details = event.details
    return {
        "id": event.pk,
        "kind": event.kind,
        "actor": _name(actor),
        "target": _name(event.target),
        "role": details.get("to"),
        "fields": details.get("fields", []),
        "reason": details.get("reason"),
        "was_declined": details.get("declined", False),
        "created_at": event.created_at,
    }


def list_events(slug: str, actor, cursor: str | None) -> dict:
    """The clan's history, newest first, for members who may read it."""
    clan, membership = access.visible_clan(slug, actor)
    access.require_permission(membership, "view_events")
    events = ClanEvent.objects.filter(clan=clan).select_related("actor", "target")
    if cursor:
        created_at, row_id = decode_time_cursor(cursor, "events")
        events = events.filter(
            Q(created_at__lt=created_at) | Q(created_at=created_at, pk__lt=row_id)
        )
    rows = list(events.order_by("-created_at", "-pk")[: EVENT_PAGE_SIZE + 1])
    page = rows[:EVENT_PAGE_SIZE]
    return {
        "items": [_event_out(event) for event in page],
        "next_cursor": encode_cursor("events", page[-1].created_at, page[-1].pk)
        if len(rows) > EVENT_PAGE_SIZE
        else None,
    }
