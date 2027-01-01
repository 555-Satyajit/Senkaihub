"""Everything that puts people in a clan or takes them out. Each service locks the clan first."""

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from apps.clans import access
from apps.clans.applications import close_applications
from apps.clans.events import record_event
from apps.clans.models import (
    Clan,
    ClanApplication,
    ClanBan,
    ClanEvent,
    ClanInvite,
    ClanMembership,
    ClanRole,
)
from apps.media.services import discard_clan_uploads
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.realtime.publisher import publish_access_changed
from apps.wars.withdrawals import withdraw_from_clan
from common.errors import RuleViolation


def check_not_banned(clan: Clan, user) -> None:
    if ClanBan.objects.filter(clan=clan, user=user).exists():
        raise RuleViolation("banned_from_clan", "You can't join this clan.", status=403)


def check_has_room(clan: Clan) -> None:
    # Counts the rows, which can't drift; exact while the clan is locked.
    if ClanMembership.objects.filter(clan=clan).count() >= settings.CLAN_MAX_MEMBERS:
        raise RuleViolation("clan_full", "This clan is full.", status=409)


def check_has_no_clan(user) -> None:
    if ClanMembership.objects.filter(user=user).exists():
        raise access.already_in_clan()


def close_direct_invites(clan: Clan, user) -> None:
    """Withdraw the user's own unused invites to this clan. The caller has locked the clan."""
    ClanInvite.objects.filter(clan=clan, invitee=user, revoked_at__isnull=True, uses=0).update(
        revoked_at=timezone.now()
    )


def close_links_of(clan: Clan, user) -> None:
    """Withdraw the links this person made, so that they can't come back with one of their own."""
    ClanInvite.objects.filter(
        clan=clan, created_by=user, invitee__isnull=True, revoked_at__isnull=True
    ).update(revoked_at=timezone.now())


def add_member(clan: Clan, user, *, actor=None) -> ClanMembership:
    """Make `user` a member. The only way into a clan that already exists.

    The caller decides whether this person may skip the join policy; the rest is checked here.
    `actor` is whoever let them in, if not the user.
    """
    with transaction.atomic():
        clan = Clan.objects.select_for_update().get(pk=clan.pk)
        if clan.status == Clan.Status.DISBANDED:
            raise access.clan_not_found()
        access.require_active(clan)
        check_not_banned(clan, user)
        user = access.lock_user(user)
        check_has_no_clan(user)
        check_has_room(clan)
        try:
            with transaction.atomic():
                membership = ClanMembership.objects.create(clan=clan, user=user)
        except IntegrityError:
            raise access.already_in_clan() from None
        Clan.objects.filter(pk=clan.pk).update(member_count=F("member_count") + 1)
        close_applications(
            ClanApplication.objects.filter(user=user), ClanApplication.Status.CANCELLED
        )
        close_direct_invites(clan, user)
        record_event(clan, ClanEvent.Kind.JOINED, actor=actor or user, target=user)
        publish_access_changed([user.pk])
    return membership


def remove_member(membership: ClanMembership) -> None:
    """Take someone out. The caller has locked the clan and records why they left."""
    # First, so that their streams close before anything else goes out after the commit.
    publish_access_changed([membership.user_id])
    withdraw_from_clan(membership.clan_id, [membership.user_id])
    membership.delete()
    Clan.objects.filter(pk=membership.clan_id).update(member_count=F("member_count") - 1)


def leave_clan(user, slug: str) -> None:
    """Leave the clan. Whoever is the last one there disbands it."""
    with transaction.atomic():
        clan, membership = access.lock_visible_clan(slug, user)
        access.require_member(membership)
        if membership.role == ClanRole.LEADER:
            # Everyone else may leave a suspended clan, so that they can join another one.
            access.require_active(clan)
        # Not always the leader: a clan whose leader's account was deleted has none.
        if not ClanMembership.objects.filter(clan=clan).exclude(pk=membership.pk).exists():
            disband_clan(clan, actor=user)
            return
        if membership.role == ClanRole.LEADER:
            raise RuleViolation(
                "leader_must_transfer",
                "Hand the clan to someone else before you leave.",
                status=409,
            )
        remove_member(membership)
        record_event(clan, ClanEvent.Kind.LEFT, actor=user, target=user)


def remove_deleted_user(instance, **kwargs) -> None:
    """Take someone out of their clan because their account is being deleted.

    Runs before a user is deleted (see apps.py), in the same transaction, in a suspended clan too.
    A deleted leader leaves the clan without one.
    """
    with transaction.atomic():
        membership = ClanMembership.objects.filter(user=instance).first()
        if membership is None:
            return
        clan = Clan.objects.select_for_update().get(pk=membership.clan_id)
        # Read again: they may have left or been kicked while this waited for the clan.
        membership = ClanMembership.objects.filter(clan=clan, user=instance).first()
        if membership is None:
            return
        remove_member(membership)
        # No actor or target: the event would point at an account that is about to be gone.
        record_event(clan, ClanEvent.Kind.LEFT, details={"reason": "account_deleted"})
        if not ClanMembership.objects.filter(clan=clan).exists():
            disband_clan(clan)


def disband_clan(clan: Clan, *, actor=None) -> None:
    """Close the clan for good. Its name, slug and tag stay reserved (services.create_clan).

    Its crest and banner files are deleted once this commits.
    """
    with transaction.atomic():
        clan = Clan.objects.select_for_update().get(pk=clan.pk)
        if clan.status == Clan.Status.DISBANDED:
            return
        clan.status = Clan.Status.DISBANDED
        clan.disbanded_at = timezone.now()
        clan.member_count = 0
        uploads = [upload for upload in (clan.crest_upload, clan.banner_upload) if upload]
        clan.crest_upload = clan.banner_upload = None
        clan.crest_url = clan.banner_url = ""
        clan.save(
            update_fields=[
                "status",
                "disbanded_at",
                "member_count",
                "crest_upload",
                "banner_upload",
                "crest_url",
                "banner_url",
                "updated_at",
            ]
        )
        discard_clan_uploads(uploads)
        members = ClanMembership.objects.filter(clan=clan)
        publish_access_changed(members.values_list("user_id", flat=True))
        notify(
            members.values_list("user_id", flat=True),
            Notification.Kind.CLAN_DISBANDED,
            actor=actor,
            clan=clan,
        )
        withdraw_from_clan(clan.pk)
        members.delete()
        close_applications(
            ClanApplication.objects.filter(clan=clan), ClanApplication.Status.CANCELLED
        )
        record_event(clan, ClanEvent.Kind.DISBANDED, actor=actor)
