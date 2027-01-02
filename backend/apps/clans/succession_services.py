"""Finding a new leader for clans whose leader is gone."""

import logging
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.clans.events import record_event
from apps.clans.membership_services import disband_clan
from apps.clans.models import Clan, ClanEvent, ClanMembership, ClanRole
from apps.clans.role_services import notify_leader_changed
from apps.clans.selectors import by_rank

logger = logging.getLogger(__name__)


def _active_members(cutoff: datetime) -> QuerySet[ClanMembership]:
    """Members who can sign in and were here since `cutoff`. New accounts count from sign-up."""
    return ClanMembership.objects.annotate(
        last_seen=Coalesce("user__last_active_at", "user__date_joined")
    ).filter(user__is_active=True, user__deletion_requested_at__isnull=True, last_seen__gt=cutoff)


def replace_inactive_leaders() -> int:
    """Give each clan without an active leader a new one. Returns how many changed hands.

    Running it again changes nothing: the new leaders are active.
    """
    cutoff = timezone.now() - timedelta(days=settings.CLAN_LEADER_INACTIVE_DAYS)
    active_leader = _active_members(cutoff).filter(clan=OuterRef("pk"), role=ClanRole.LEADER)
    clan_ids = list(
        Clan.objects.filter(~Exists(active_leader), status=Clan.Status.ACTIVE)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    replaced = 0
    for clan_id in clan_ids:
        try:
            replaced += _replace_leader(clan_id, cutoff)
        except Exception:  # one broken clan mustn't keep the others without a leader
            logger.exception("Could not replace the leader of clan %s", clan_id)
    return replaced


def _replace_leader(clan_id: int, cutoff: datetime) -> bool:
    with transaction.atomic():
        clan = Clan.objects.select_for_update().get(pk=clan_id)
        if clan.status != Clan.Status.ACTIVE:
            return False
        members = ClanMembership.objects.filter(clan=clan)
        if not members.exists():
            disband_clan(clan)
            return False
        active = _active_members(cutoff).filter(clan=clan)
        # Checked again under the lock: they may be back, or have handed the clan over.
        if active.filter(role=ClanRole.LEADER).exists():
            return False
        successor = active.select_related("user").order_by(by_rank(), "joined_at", "pk").first()
        if successor is None:
            return False
        # Demote first: the database allows only one leader at any moment.
        members.filter(role=ClanRole.LEADER).update(role=ClanRole.MEMBER)
        ClanMembership.objects.filter(pk=successor.pk).update(role=ClanRole.LEADER)
        record_event(
            clan,
            ClanEvent.Kind.LEADER_CHANGED,
            target=successor.user,
            details={"reason": "inactive"},
        )
        notify_leader_changed(clan, successor)
    return True
