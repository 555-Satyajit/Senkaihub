"""Running a clan: roles, kicks, bans, handing over and disbanding.

Nobody can act on someone of an equal or higher role. Each service locks the clan first.
"""

from django.conf import settings
from django.db import transaction

from apps.clans import access
from apps.clans.applications import close_applications
from apps.clans.events import record_event
from apps.clans.membership_services import (
    close_direct_invites,
    close_links_of,
    disband_clan,
    remove_member,
)
from apps.clans.models import (
    Clan,
    ClanApplication,
    ClanBan,
    ClanEvent,
    ClanMembership,
    ClanRole,
)
from apps.clans.permissions import outranks
from apps.clans.text import clean_text
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.users.selectors import user_by_username
from common.errors import RuleViolation

BAN_REASON_MAX = 200
# `leader` is missing on purpose: it only changes hands through transfer_leadership.
ASSIGNABLE_ROLES = (ClanRole.CO_LEADER, ClanRole.OFFICER, ClanRole.MEMBER)


def _member_not_found() -> RuleViolation:
    return RuleViolation("member_not_found", "That person isn't in this clan.", status=404)


def _check_not_self(actor, user_id: int) -> None:
    if actor.pk == user_id:
        raise RuleViolation("cannot_target_self", "You can't do that to yourself.")


def _member(clan: Clan, username: str) -> ClanMembership:
    if "\x00" in username:  # Postgres refuses NUL characters
        raise _member_not_found()
    membership = (
        ClanMembership.objects.select_related("user")
        .filter(clan=clan, user__username__iexact=username)
        .first()
    )
    if membership is None:
        raise _member_not_found()
    return membership


def _target(clan: Clan, actor_membership: ClanMembership, username: str) -> ClanMembership:
    """The member being acted on, once the actor is known to outrank them."""
    target = _member(clan, username)
    _check_not_self(actor_membership.user, target.user_id)
    if not outranks(actor_membership.role, target.role):
        raise access.insufficient_role()
    return target


def _has_seat(clan: Clan, role: str, *, besides: ClanMembership) -> bool:
    """Whether one more person fits in `role`. Exact while the clan is locked."""
    limits = {
        ClanRole.CO_LEADER: settings.CLAN_MAX_CO_LEADERS,
        ClanRole.OFFICER: settings.CLAN_MAX_OFFICERS,
    }
    if role not in limits:
        return True
    holders = ClanMembership.objects.filter(clan=clan, role=role).exclude(pk=besides.pk)
    return holders.count() < limits[role]


def change_role(actor, slug: str, username: str, role: str) -> ClanMembership:
    with transaction.atomic():
        clan, membership = access.lock_clan_to_manage(slug, actor, "manage_roles")
        if role not in ASSIGNABLE_ROLES:
            raise RuleViolation("invalid_role", "Pick co-leader, officer or member.", field="role")
        target = _target(clan, membership, username)
        # The new role has to be below the actor's own, so a co-leader can't appoint co-leaders.
        if not outranks(membership.role, role):
            raise access.insufficient_role()
        if target.role == role:
            return target
        if not _has_seat(clan, role, besides=target):
            raise RuleViolation("role_full", "Every place for that role is taken.", status=409)
        old_role, target.role = target.role, role
        target.save(update_fields=["role"])
        record_event(
            clan,
            ClanEvent.Kind.ROLE_CHANGED,
            actor=actor,
            target=target.user,
            details={"from": old_role, "to": role},
        )
        notify(
            [target.user_id],
            Notification.Kind.CLAN_ROLE_CHANGED,
            actor=actor,
            clan=clan,
            data={"role": role},
        )
    return target


def _notify_removed(clan: Clan, user_id: int) -> None:
    # Without the officer's name, and a ban reads like a kick.
    notify([user_id], Notification.Kind.CLAN_KICKED, clan=clan)


def kick_member(actor, slug: str, username: str) -> None:
    """Remove a member. They may join or apply again; a ban stops that."""
    with transaction.atomic():
        clan, membership = access.lock_clan_to_manage(slug, actor, "kick_members")
        target = _target(clan, membership, username)
        remove_member(target)
        close_links_of(clan, target.user)
        record_event(clan, ClanEvent.Kind.KICKED, actor=actor, target=target.user)
        _notify_removed(clan, target.user_id)


def ban_user(actor, slug: str, username: str, *, reason: str = "") -> ClanBan:
    """Keep someone out, member or not. A current member is removed."""
    reason = clean_text(reason, field="reason", max_length=BAN_REASON_MAX, check_terms=False)
    with transaction.atomic():
        clan, membership = access.lock_clan_to_manage(slug, actor, "kick_members")
        user = user_by_username(username)
        if user is None:
            raise RuleViolation("member_not_found", "User not found.", status=404)
        _check_not_self(actor, user.pk)
        if ClanBan.objects.filter(clan=clan, user=user).exists():
            raise RuleViolation("already_banned", "They're already banned.", status=409)
        target = ClanMembership.objects.filter(clan=clan, user=user).first()
        if target is not None:
            if not outranks(membership.role, target.role):
                raise access.insufficient_role()
            remove_member(target)
            _notify_removed(clan, user.pk)
        ban = ClanBan.objects.create(clan=clan, user=user, banned_by=actor, reason=reason)
        close_applications(
            ClanApplication.objects.filter(clan=clan, user=user),
            ClanApplication.Status.CANCELLED,
            by=actor,
        )
        close_direct_invites(clan, user)
        close_links_of(clan, user)
        record_event(
            clan,
            ClanEvent.Kind.BANNED,
            actor=actor,
            target=user,
            details={"was_member": target is not None},
        )
    return ban


def unban_user(actor, slug: str, username: str) -> None:
    with transaction.atomic():
        clan, _ = access.lock_clan_to_manage(slug, actor, "kick_members")
        ban = (
            ClanBan.objects.select_related("user")
            # Postgres refuses NUL characters, and no username has one.
            .filter(clan=clan, user__username__iexact=username.replace("\x00", " "))
            .first()
        )
        if ban is None:
            raise RuleViolation("member_not_found", "They aren't banned.", status=404)
        ban.delete()
        record_event(clan, ClanEvent.Kind.UNBANNED, actor=actor, target=ban.user)


def notify_leader_changed(clan: Clan, new_leader: ClanMembership, *, actor=None) -> None:
    notify(
        ClanMembership.objects.filter(clan=clan).values_list("user_id", flat=True),
        Notification.Kind.CLAN_LEADER_CHANGED,
        actor=actor,
        clan=clan,
        data={"leader_id": new_leader.user_id},
    )


def transfer_leadership(actor, slug: str, username: str) -> None:
    """Hand the clan to another member. The old leader becomes a co-leader if there is a seat."""
    with transaction.atomic():
        clan, old_leader = access.lock_clan_to_manage(slug, actor, "transfer_leadership")
        new_leader = _target(clan, old_leader, username)
        # The new leader may be leaving a co-leader seat, so that one counts as free.
        has_seat = _has_seat(clan, ClanRole.CO_LEADER, besides=new_leader)
        # Demote first: the database allows only one leader at any moment.
        old_leader.role = ClanRole.CO_LEADER if has_seat else ClanRole.MEMBER
        old_leader.save(update_fields=["role"])
        new_leader.role = ClanRole.LEADER
        new_leader.save(update_fields=["role"])
        record_event(
            clan,
            ClanEvent.Kind.LEADER_CHANGED,
            actor=actor,
            target=new_leader.user,
            details={"old_leader_role": old_leader.role},
        )
        notify_leader_changed(clan, new_leader, actor=actor)


def disband(actor, slug: str, *, confirm_name: str) -> None:
    with transaction.atomic():
        clan, _ = access.lock_clan_to_manage(slug, actor, "disband")
        if confirm_name.strip() != clan.name:
            raise RuleViolation(
                "name_mismatch", "Type the clan's name exactly as shown.", field="confirm_name"
            )
        disband_clan(clan, actor=actor)
