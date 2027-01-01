"""Moves wars forward. Each step has its own transaction, locks the war and checks that it is due.

Running it twice, or on two workers at once, therefore does each step once. After a break it
catches up through every missed step in order.
"""

import logging
from collections.abc import Callable
from datetime import datetime

from django.db import IntegrityError, connection, transaction
from django.db.models import F, Max
from django.utils import timezone

from apps.clans.models import Clan
from apps.flags.services import is_feature_enabled
from apps.wars import (
    access,
    blind_copies,
    calendar,
    entry_services,
    lineups,
    matching,
    notices,
    results,
    standings,
)
from apps.wars.models import FINAL_STATUSES, War, WarSeason, WarTheme

logger = logging.getLogger(__name__)

MIN_CLANS = 2


def advance_wars(now: datetime | None = None) -> None:
    """Do everything that is due. Results come first: the next war's pairing needs their points."""
    now = now or timezone.now()
    unfinished = War.objects.exclude(status__in=FINAL_STATUSES).order_by("starts_at")
    for war_id in list(unfinished.values_list("pk", flat=True)):
        try:
            advance_war(war_id, now)
        except Exception:
            # The next run tries again. Another war mustn't wait for this one.
            logger.exception("Could not move war %s forward", war_id)
    blind_copies.delete_finished()
    finish_season(now)
    if is_feature_enabled("clans.wars"):
        open_war(now)


def advance_war(war_id: int, now: datetime) -> None:
    while True:
        status = War.objects.values_list("status", flat=True).get(pk=war_id)
        step = STEPS.get(status)
        if step is None or not step(war_id, now):
            return


def _lock_due(war_id: int, status: str, due_field: str, now: datetime) -> War | None:
    """The locked war if this step is due and nobody else has done it meanwhile."""
    return (
        War.objects.select_for_update()
        .filter(pk=war_id, status=status, **{f"{due_field}__lte": now})
        .first()
    )


def _set_status(war: War, status: str) -> None:
    war.status = status
    war.save(update_fields=["status"])


@transaction.atomic
def close_registration(war_id: int, now: datetime) -> bool:
    """Pair the registered clans, or cancel the war when there are too few."""
    war = _lock_due(war_id, War.Status.REGISTRATION, "registration_closes_at", now)
    if war is None:
        return False
    # Those that disbanded or were suspended since they registered are left out.
    clans = Clan.objects.filter(war_registrations__war=war, status=Clan.Status.ACTIVE)
    clan_ids = list(clans.values_list("pk", flat=True))
    if len(clan_ids) < MIN_CLANS:
        _cancel(war)
        return True
    matching.create_matches(war, clan_ids, points=standings.points_of(war.season))
    _set_status(war, War.Status.SUBMISSION)
    notices.tell_matched(war)
    return True


def _lock_clans(war: War) -> None:
    """After the war, before its posts. Nobody leaves a clan while its entries are settled."""
    clans = Clan.objects.select_for_update(of=("self",)).filter(war_registrations__war=war)
    list(clans.order_by("pk").values_list("pk", flat=True))


@transaction.atomic
def _close_lineups(war_id: int, now: datetime) -> None:
    war = _lock_due(war_id, War.Status.SUBMISSION, "submissions_close_at", now)
    if war is None or war.lineups_closed_at is not None:
        return
    _lock_clans(war)
    lineups.close(war)
    war.lineups_closed_at = now
    war.save(update_fields=["lineups_closed_at"])


@transaction.atomic
def _open_voting(war_id: int, now: datetime) -> bool:
    war = _lock_due(war_id, War.Status.SUBMISSION, "submissions_close_at", now)
    if war is None:
        return False
    _set_status(war, War.Status.VOTING)
    return True


def close_submissions(war_id: int, now: datetime) -> bool:
    """Make the lineups final, then open voting once every drawing has its anonymous copy.

    While storage is down the war stays here, and the next run carries on. Once voting would be
    over anyway, nobody needs the copies any more.
    """
    _close_lineups(war_id, now)
    still_votes = War.objects.filter(pk=war_id, voting_closes_at__gt=now).exists()
    if still_votes and not blind_copies.make_missing(war_id):
        return False
    return _open_voting(war_id, now)


@transaction.atomic
def close_voting(war_id: int, now: datetime) -> bool:
    war = _lock_due(war_id, War.Status.VOTING, "voting_closes_at", now)
    if war is None:
        return False
    _set_status(war, War.Status.REVIEW)
    return True


@transaction.atomic
def publish(war_id: int, now: datetime) -> bool:
    war = _lock_due(war_id, War.Status.REVIEW, "results_at", now)
    if war is None:
        return False
    season = standings.lock_season(war.season_id)
    _lock_clans(war)
    access.lock_posts(war)
    results.settle_matches(war)
    entry_services.unseal(war, publish=True)
    _set_status(war, War.Status.PUBLISHED)
    standings.rebuild(season)
    notices.tell_results(war)
    return True


# What ends each status. A step returns whether it moved the war on.
STEPS: dict[str, Callable[[int, datetime], bool]] = {
    War.Status.REGISTRATION: close_registration,
    War.Status.SUBMISSION: close_submissions,
    War.Status.VOTING: close_voting,
    War.Status.REVIEW: publish,
}


def _cancel(war: War) -> None:
    _lock_clans(war)
    entry_services.unseal(war, publish=False)
    _set_status(war, War.Status.CANCELLED)
    notices.tell_cancelled(war)


def cancel_war(war_id: int) -> bool:
    """Call the war off, for admins. False if it is already over."""
    with transaction.atomic():
        war = War.objects.select_for_update().get(pk=war_id)
        if war.status in FINAL_STATUSES:
            return False
        _cancel(war)
    return True


def finish_season(now: datetime) -> None:
    """End the season once its last war is over."""
    with transaction.atomic():
        season = (
            WarSeason.objects.select_for_update()
            .filter(status=WarSeason.Status.ACTIVE, ends_at__lte=now)
            .first()
        )
        if season is None or season.wars.exclude(status__in=FINAL_STATUSES).exists():
            return
        season.status = WarSeason.Status.FINISHED
        season.save(update_fields=["status"])
        standings.give_awards(season)


def _lock_opening() -> None:
    """One worker at a time. There may be no row to lock yet: this can be the first season."""
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext('wars:open'))")


def _season_for(slot: calendar.Slot) -> WarSeason | None:
    """The running season, or a new one. None while the last one still has to finish."""
    season = WarSeason.objects.filter(status=WarSeason.Status.ACTIVE).first()
    if season is not None:
        return season if slot.starts_at < season.ends_at else None
    last = WarSeason.objects.aggregate(number=Max("number"))["number"] or 0
    return WarSeason.objects.create(
        number=last + 1,
        starts_at=slot.starts_at,
        ends_at=slot.starts_at + calendar.season_length(),
    )


def _take_theme(now: datetime) -> WarTheme | None:
    """The one an admin chose, otherwise the least recently used."""
    theme = (
        WarTheme.objects.select_for_update()
        .filter(is_active=True)
        .order_by("-is_next", F("last_used_at").asc(nulls_first=True), "pk")
        .first()
    )
    if theme is not None:
        theme.is_next, theme.last_used_at = False, now
        theme.save(update_fields=["is_next", "last_used_at"])
    return theme


def open_war(now: datetime) -> War | None:
    """Open this week's war, unless there is one or its registration would already be over."""
    slot = calendar.slot_at(now)
    if now >= slot.registration_closes_at or War.objects.filter(starts_at=slot.starts_at).exists():
        return None
    try:
        with transaction.atomic():
            _lock_opening()
            if War.objects.filter(starts_at=slot.starts_at).exists():
                return None
            # Its points count for this war's pairing.
            if War.objects.exclude(status__in=FINAL_STATUSES).exists():
                return None
            season = _season_for(slot)
            if season is None:
                return None
            theme = _take_theme(now)
            if theme is None:
                # An exception, so that a season created for this war goes too.
                raise NoThemeError
            return War.objects.create(
                season=season,
                number=(slot.starts_at - season.starts_at) // calendar.slot_length() + 1,
                theme=theme,
                starts_at=slot.starts_at,
                registration_closes_at=slot.registration_closes_at,
                submissions_close_at=slot.submissions_close_at,
                voting_closes_at=slot.voting_closes_at,
                results_at=slot.results_at,
            )
    except NoThemeError:
        logger.error("No clan war this week: there are no active themes (run seed_war_themes)")
    except IntegrityError:
        logger.info("Another worker opened the war of %s", slot.starts_at)
    return None


class NoThemeError(Exception):
    pass


def choose_next_theme(theme_id: int) -> WarTheme:
    """Use this theme for the next war, instead of the least recently used one."""
    with transaction.atomic():
        _lock_opening()
        WarTheme.objects.filter(is_next=True).update(is_next=False)
        theme = WarTheme.objects.select_for_update().get(pk=theme_id)
        theme.is_next = True
        theme.save(update_fields=["is_next"])
    return theme
