"""Inviting people, and their answers. An invite skips the join policy, never a ban, the member
limit or the one-clan rule: membership_services.add_member checks those as always."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.clans import access, selectors
from apps.clans.events import record_event
from apps.clans.membership_services import add_member, close_direct_invites
from apps.clans.models import Clan, ClanBan, ClanEvent, ClanInvite, ClanMembership
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.users.selectors import user_by_username
from apps.users.visibility import is_hidden
from common.errors import RuleViolation


def _not_your_invite() -> RuleViolation:
    return RuleViolation("not_your_invite", "This invite is for someone else.", status=403)


def _invite_expired() -> RuleViolation:
    return RuleViolation(
        "invite_expired", "This invite has expired, was used up or was withdrawn.", status=410
    )


def _check_can_be_invited(clan: Clan, username: str, actor):
    """The user to invite. Having a clan already is fine: they may leave it for this one.

    Somebody hidden from the inviter gets the answer for a name that doesn't exist."""
    user = user_by_username(username)
    if user is None or is_hidden(actor, user.pk):
        raise RuleViolation("member_not_found", "User not found.", status=404, field="username")
    if ClanMembership.objects.filter(clan=clan, user=user).exists():
        raise RuleViolation("already_in_clan", "They're already in this clan.", status=409)
    if ClanBan.objects.filter(clan=clan, user=user).exists():
        raise RuleViolation(
            "banned_from_clan", "They're banned from this clan. Unban them first.", status=403
        )
    if selectors.open_invites().filter(clan=clan, invitee=user).exists():
        raise RuleViolation("already_invited", "They already have an open invite.", status=409)
    since = timezone.now() - timedelta(days=settings.CLAN_REINVITE_COOLDOWN_DAYS)
    declined = ClanEvent.objects.filter(
        clan=clan, kind=ClanEvent.Kind.INVITE_REVOKED, target=user, details__declined=True
    )
    if declined.filter(created_at__gt=since).exists():
        raise RuleViolation(
            "reinvite_too_soon",
            "They turned down an invite recently. Wait a while before inviting them again.",
            status=429,
        )
    return user


def _create(actor, slug: str, *, username: str | None, days: int, max_uses: int) -> ClanInvite:
    with transaction.atomic():
        clan, _ = access.lock_clan_to_manage(slug, actor, "invite")
        invitee = None
        if username is not None:
            invitee = _check_can_be_invited(clan, username, actor)
            # An expired one still counts for the database's "one open invite" rule.
            close_direct_invites(clan, invitee)
        if selectors.open_invites().filter(clan=clan).count() >= settings.CLAN_MAX_OPEN_INVITES:
            raise RuleViolation(
                "too_many_invites", "Too many open invites. Revoke one first.", status=409
            )
        invite = ClanInvite.objects.create(
            clan=clan,
            created_by=actor,
            invitee=invitee,
            code=secrets.token_urlsafe(12),
            expires_at=timezone.now() + timedelta(days=days),
            max_uses=max_uses,
        )
        # Never the code: whoever reads the log could use it.
        record_event(
            clan,
            ClanEvent.Kind.INVITE_CREATED,
            actor=actor,
            target=invitee,
            details={} if invitee else {"max_uses": max_uses},
        )
        if invitee is not None:
            notify(
                [invitee.pk],
                Notification.Kind.CLAN_INVITED,
                actor=actor,
                clan=clan,
                data={"invite_code": invite.code},
                # One per clan, for the newest invite: revoking and inviting again isn't a new one.
                dedupe_key=f"invite:{clan.pk}",
                replace=True,
            )
    return invite


def invite_user(actor, slug: str, username: str) -> ClanInvite:
    """An invite for one person, which works once."""
    return _create(
        actor, slug, username=username, days=settings.CLAN_DIRECT_INVITE_DAYS, max_uses=1
    )


def create_invite_link(actor, slug: str, *, expires_in_days: int, max_uses: int) -> ClanInvite:
    """An invite for whoever has the link."""
    return _create(actor, slug, username=None, days=expires_in_days, max_uses=max_uses)


def revoke_invite(actor, slug: str, invite_id: int) -> None:
    """Doing it twice, or to one that is used up, is fine: the invite is closed either way."""
    with transaction.atomic():
        clan, _ = access.lock_clan_to_manage(slug, actor, "invite")
        invite = (
            ClanInvite.objects.select_related("invitee").filter(clan=clan, pk=invite_id).first()
        )
        if invite is None:
            raise selectors.invite_not_found()
        if invite.is_open:
            _close(clan, invite, actor=actor)


def _close(clan: Clan, invite: ClanInvite, *, actor, details: dict | None = None) -> None:
    ClanInvite.objects.filter(pk=invite.pk).update(revoked_at=timezone.now())
    record_event(
        clan, ClanEvent.Kind.INVITE_REVOKED, actor=actor, target=invite.invitee, details=details
    )


def _lock_invite(code: str, user) -> tuple[Clan, ClanInvite]:
    """The invite as it is once its clan is locked. 404 when this person can't see the clan."""
    found = selectors.visible_invite(code, user)
    clan = Clan.objects.select_for_update().get(pk=found.clan_id)
    return clan, selectors.visible_invite(code, user)


def accept_invite(user, code: str) -> Clan:
    with transaction.atomic():
        clan, invite = _lock_invite(code, user)
        access.require_active(clan)
        if invite.invitee_id not in (None, user.pk):
            raise _not_your_invite()
        # Before looking at the invite: accepting twice shouldn't read as "expired".
        if ClanMembership.objects.filter(clan=clan, user=user).exists():
            raise access.already_in_clan()
        if not invite.is_open:
            raise _invite_expired()
        # If add_member refuses, this is rolled back with it, so the use doesn't count.
        ClanInvite.objects.filter(pk=invite.pk).update(uses=F("uses") + 1)
        add_member(clan, user, actor=invite.created_by)
    return clan


def decline_invite(user, code: str) -> None:
    with transaction.atomic():
        clan, invite = _lock_invite(code, user)
        if invite.invitee_id != user.pk:
            raise _not_your_invite()
        if not invite.is_open:
            raise _invite_expired()
        _close(clan, invite, actor=user, details={"declined": True})
