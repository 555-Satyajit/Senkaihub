"""Joining a clan, or asking to, and the officers' answers."""

from datetime import timedelta
from typing import Literal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.clans import access, selectors
from apps.clans.applications import close_applications
from apps.clans.events import record_event
from apps.clans.membership_services import (
    add_member,
    check_has_no_clan,
    check_has_room,
    check_not_banned,
)
from apps.clans.models import Clan, ClanApplication, ClanEvent, ClanMembership
from apps.clans.permissions import roles_with
from apps.clans.text import clean_text
from apps.notifications.models import Notification
from apps.notifications.services import notify
from common.errors import RuleViolation

MESSAGE_MAX = 300


def join_clan(user, slug: str, *, message: str = "") -> Literal["joined", "pending"]:
    """Join an open clan at once, or apply to one that reviews its applicants."""
    message = clean_text(message, field="message", max_length=MESSAGE_MAX, check_terms=False)
    with transaction.atomic():
        clan, membership = access.lock_visible_clan(slug, user)
        access.require_active(clan)
        if membership is not None:
            raise access.already_in_clan()
        if clan.join_policy == Clan.JoinPolicy.OPEN:
            add_member(clan, user)
            return "joined"
        check_not_banned(clan, user)
        if clan.join_policy == Clan.JoinPolicy.INVITE:
            raise RuleViolation("invite_only", "This clan is invite only.", status=403)
        _apply(clan, user, message)
        return "pending"


def _apply(clan: Clan, user, message: str) -> None:
    # Two applications to different clans hold different clan locks, so the limit needs this one.
    user = access.lock_user(user)
    check_has_no_clan(user)
    check_has_room(clan)
    mine = ClanApplication.objects.filter(clan=clan, user=user)
    if selectors.live_applications().filter(clan=clan, user=user).exists():
        raise RuleViolation("already_applied", "You've already applied to this clan.", status=409)
    if selectors.pending_applications_of(user).count() >= settings.CLAN_MAX_PENDING_APPLICATIONS:
        raise RuleViolation(
            "too_many_applications",
            "You have too many open applications. Cancel one or wait for an answer.",
            status=409,
        )
    since = timezone.now() - timedelta(hours=settings.CLAN_REAPPLY_COOLDOWN_HOURS)
    if mine.filter(status=ClanApplication.Status.REJECTED, decided_at__gt=since).exists():
        raise RuleViolation(
            "reapply_too_soon",
            "This clan turned you down recently. Wait a day before applying again.",
            status=429,
        )
    # An old one the daily job hasn't closed yet would block the new one.
    close_applications(mine, ClanApplication.Status.EXPIRED)
    ClanApplication.objects.create(clan=clan, user=user, message=message)
    reviewers = ClanMembership.objects.filter(clan=clan, role__in=roles_with("review_applications"))
    notify(
        reviewers.values_list("user_id", flat=True),
        Notification.Kind.CLAN_APPLICATION,
        actor=user,
        clan=clan,
        # Once a day, so applying and cancelling over and over doesn't flood the officers.
        dedupe_key=f"application:{clan.pk}:{user.pk}:{timezone.now():%Y-%m-%d}",
    )


def cancel_application(user, slug: str) -> None:
    with transaction.atomic():
        clan = access.lock_clan(slug)
        mine = selectors.live_applications().filter(clan=clan, user=user)
        if not close_applications(mine, ClanApplication.Status.CANCELLED, by=user):
            raise access.application_not_found()


def _lock_to_decide(actor, slug: str, application_id: int) -> tuple[Clan, ClanApplication]:
    clan, membership = access.lock_visible_clan(slug, actor)
    access.require_reviewer(membership)
    access.require_active(clan)
    # Not locked: add_member has to lock the applicant first (see access.py).
    application = (
        ClanApplication.objects.select_related("user").filter(clan=clan, pk=application_id).first()
    )
    if application is None:
        raise access.application_not_found()
    expired = application.created_at <= selectors.application_deadline()
    if application.status != ClanApplication.Status.PENDING or expired:
        raise _application_closed()
    return clan, application


def _application_closed() -> RuleViolation:
    return RuleViolation(
        "application_closed", "That application was already answered or withdrawn.", status=409
    )


def accept_application(actor, slug: str, application_id: int) -> ClanMembership:
    with transaction.atomic():
        clan, application = _lock_to_decide(actor, slug, application_id)
        this_one = ClanApplication.objects.filter(pk=application.pk)
        try:
            membership = add_member(clan, application.user, actor=actor)
        except RuleViolation as exc:
            if exc.code != "already_in_clan":
                raise
            # They joined another clan meanwhile. Keep that, and raise once it is saved.
            close_applications(this_one, ClanApplication.Status.CANCELLED)
        else:
            # add_member closed all of the applicant's applications as cancelled, this one too.
            this_one.update(
                status=ClanApplication.Status.ACCEPTED,
                decided_by=actor,
                decided_at=timezone.now(),
            )
            record_event(
                clan, ClanEvent.Kind.APPLICATION_ACCEPTED, actor=actor, target=application.user
            )
            notify([application.user_id], Notification.Kind.CLAN_ACCEPTED, actor=actor, clan=clan)
            return membership
    raise RuleViolation("already_in_clan", "They have joined another clan.", status=409)


def reject_application(actor, slug: str, application_id: int) -> None:
    with transaction.atomic():
        clan, application = _lock_to_decide(actor, slug, application_id)
        this_one = ClanApplication.objects.filter(pk=application.pk)
        if not close_applications(this_one, ClanApplication.Status.REJECTED, by=actor):
            raise _application_closed()  # joined another clan a moment ago
        record_event(
            clan, ClanEvent.Kind.APPLICATION_REJECTED, actor=actor, target=application.user
        )
        # Without the officer's name: the answer is the clan's.
        notify([application.user_id], Notification.Kind.CLAN_REJECTED, clan=clan)


def expire_applications() -> int:
    """Close the applications nobody answered in time. They already count as expired everywhere."""
    with transaction.atomic():
        return close_applications(
            ClanApplication.objects.filter(created_at__lte=selectors.application_deadline()),
            ClanApplication.Status.EXPIRED,
        )
