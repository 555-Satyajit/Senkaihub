"""Telling clans about their war. One key per war and kind: a repeated step tells nobody twice."""

from collections.abc import Iterable

from apps.clans.models import Clan, ClanMembership
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.wars import standings
from apps.wars.models import War


def _tell_clans(war: War, clans: Iterable[Clan], kind: str, data: dict | None = None) -> None:
    for clan in clans:
        members = ClanMembership.objects.filter(clan=clan).values_list("user_id", flat=True)
        notify(members, kind, clan=clan, data=data, dedupe_key=f"{kind}:{war.pk}")


def tell_matched(war: War) -> None:
    for match in war.matches.select_related("clan_a", "clan_b"):
        clans = [clan for clan in (match.clan_a, match.clan_b) if clan is not None]
        data = {"war_id": war.pk, "has_bye": match.is_bye}
        _tell_clans(war, clans, Notification.Kind.WAR_MATCHED, data)


def tell_results(war: War) -> None:
    for match in war.matches.select_related("clan_a", "clan_b"):
        for clan in (match.clan_a, match.clan_b):
            if clan is not None:
                outcome = standings.outcome_for(match, clan.pk)
                data = {"war_id": war.pk, "outcome": outcome}
                _tell_clans(war, [clan], Notification.Kind.WAR_RESULT, data)


def tell_cancelled(war: War) -> None:
    clans = Clan.objects.filter(war_registrations__war=war).order_by("pk")
    _tell_clans(war, clans, Notification.Kind.WAR_CANCELLED, {"war_id": war.pk})
