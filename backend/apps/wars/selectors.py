"""What people may read about wars.

Nothing here may hint at entries, lineups, duels or votes before the war is published.
"""

from django.conf import settings
from django.utils import timezone

from apps.clans.models import Clan, ClanMembership
from apps.clans.permissions import has_permission
from apps.clans.selectors import clan_mini, membership_of
from apps.wars import access, calendar
from apps.wars.models import War, WarMatch, WarRegistration
from common.errors import RuleViolation

MAX_ID = 2**63 - 1


def shown_clan(clan: Clan | None) -> dict | None:
    """Only active clans, as on posts: a name that an admin hid mustn't live on in its wars."""
    return clan_mini(clan) if clan is not None and clan.status == Clan.Status.ACTIVE else None


def _match_out(match: WarMatch, war: War) -> dict:
    return {
        "id": match.pk,
        "clan_a": shown_clan(match.clan_a),
        "clan_b": shown_clan(match.clan_b),
        "is_bye": match.is_bye,
        "result": match.result if war.status == War.Status.PUBLISHED else None,
    }


def match_of(matches: list[WarMatch], clan_id: int) -> WarMatch | None:
    return next((m for m in matches if clan_id in (m.clan_a_id, m.clan_b_id)), None)


def _viewer_out(war: War, matches: list[WarMatch], membership: ClanMembership) -> dict:
    clan = membership.clan
    is_active = clan.status == Clan.Status.ACTIVE
    can_manage = is_active and has_permission(membership.role, access.MANAGE_WAR)
    registered = WarRegistration.objects.filter(war=war, clan=clan).exists()
    match = match_of(matches, clan.pk)
    may_change_registration = can_manage and access.registration_is_open(war)
    return {
        "clan_slug": clan.slug,
        "registered": registered,
        "match_id": match.pk if match else None,
        "has_bye": match is not None and match.is_bye,
        "can_manage": can_manage,
        "can_register": may_change_registration
        and not registered
        and clan.member_count >= settings.WAR_MIN_MEMBERS,
        "can_withdraw": may_change_registration and registered,
        "can_submit": False,
    }


def war_out(war: War, viewer) -> dict:
    matches = list(war.matches.select_related("clan_a", "clan_b"))
    membership = membership_of(viewer)
    return {
        "id": war.pk,
        "season": war.season.number,
        "number": war.number,
        "theme": war.theme,
        "status": war.status,
        "starts_at": war.starts_at,
        "registration_closes_at": war.registration_closes_at,
        "submissions_close_at": war.submissions_close_at,
        "voting_closes_at": war.voting_closes_at,
        "results_at": war.results_at,
        "server_time": timezone.now(),
        "matches": [_match_out(match, war) for match in matches],
        "viewer": _viewer_out(war, matches, membership) if membership else None,
    }


def get_current_war(viewer) -> dict:
    war = access.current_war()
    if war is None:
        raise access.no_current_war()
    return war_out(war, viewer)


def get_war(war_id: int, viewer) -> dict:
    war = None
    if 0 < war_id <= MAX_ID:
        war = War.objects.select_related("season", "theme").filter(pk=war_id).first()
    if war is None:
        raise RuleViolation("war_not_found", "War not found.", status=404)
    return war_out(war, viewer)


def get_schedule() -> dict:
    now = timezone.now()
    slot = calendar.slot_at(now)
    is_due = (
        now < slot.registration_closes_at
        and not War.objects.filter(starts_at__gte=slot.starts_at).exists()
    )
    last = War.objects.filter(status=War.Status.PUBLISHED).order_by("-starts_at")
    return {
        "server_time": now,
        "next_opens_at": slot.starts_at if is_due else calendar.next_opening(now),
        "last_results_war_id": last.values_list("pk", flat=True).first(),
    }
