from datetime import timedelta

import pytest
from django.core.management import call_command

from apps.clans.membership_services import disband_clan
from apps.flags.models import FeatureFlag
from apps.flags.services import invalidate_flags_cache
from apps.notifications.models import Notification
from apps.wars import calendar, schedule
from apps.wars.models import War, WarMatch, WarSeason, WarTheme
from apps.wars.tasks import advance_wars_task
from apps.wars.tests.helpers import (
    FRIDAY,
    MONDAY,
    SUNDAY,
    TUESDAY,
    WEEK,
    WarApi,
    add_themes,
    big_clan,
    enter_clans,
)

pytestmark = pytest.mark.django_db

SECOND = timedelta(seconds=1)


def set_flag(enabled: bool) -> None:
    FeatureFlag.objects.update_or_create(
        key="clans.wars", defaults={"name": "Clan wars", "is_enabled": enabled}
    )
    invalidate_flags_cache()


def test_the_default_slot_is_a_week_from_monday(settings):
    for moment in (MONDAY, MONDAY + timedelta(days=3, hours=5), MONDAY + WEEK - SECOND):
        slot = calendar.slot_at(moment)
        assert (slot.starts_at, slot.registration_closes_at) == (MONDAY, TUESDAY)
        assert (slot.submissions_close_at, slot.voting_closes_at) == (FRIDAY, SUNDAY)
        assert slot.results_at == MONDAY + WEEK


def test_a_war_walks_through_every_status(war, clock, django_capture_on_commit_callbacks):
    clans = [big_clan(), big_clan()]
    enter_clans(war, *clans)
    assert war.status == "registration"
    for moment, before, after in (
        (TUESDAY, "registration", "submission"),
        (FRIDAY, "submission", "voting"),
        (SUNDAY, "voting", "review"),
        (MONDAY + WEEK, "review", "published"),
    ):
        with django_capture_on_commit_callbacks(execute=True):
            clock.go(moment - SECOND, runs=2)
            war.refresh_from_db()
            assert war.status == before
            clock.go(moment, runs=2)
        war.refresh_from_db()
        assert war.status == after
    assert war.matches.count() == 1
    told = Notification.objects.filter(kind="war_matched")
    assert told.count() == sum(clan.memberships.count() for clan in clans)
    # The next war opened in the run that published this one.
    assert list(War.objects.values_list("number", "status")) == [
        (2, "registration"),
        (1, "published"),
    ]


def test_a_worker_that_was_down_catches_up_in_order(war, clock):
    enter_clans(war, big_clan(), big_clan())
    clock.go(SUNDAY + timedelta(hours=1))
    war.refresh_from_db()
    assert (war.status, war.matches.count()) == ("review", 1)
    clock.go(MONDAY + 3 * WEEK)
    war.refresh_from_db()
    assert war.status == "published"
    # The weeks nobody opened stay without a war.
    assert list(War.objects.values_list("number", flat=True)) == [4, 1]


def test_a_war_opens_only_while_its_registration_would_still_run(db, clock):
    add_themes()
    clock.go(TUESDAY)
    assert not War.objects.exists()
    clock.go(MONDAY + WEEK + timedelta(hours=23))
    war = War.objects.get()
    assert war.starts_at == MONDAY + WEEK
    assert war.registration_closes_at == TUESDAY + WEEK


def test_no_war_opens_while_the_flag_is_off_but_running_ones_go_on(war, clock):
    enter_clans(war, big_clan(), big_clan())
    set_flag(False)
    clock.go(MONDAY + WEEK)
    war.refresh_from_db()
    assert war.status == "published"
    assert War.objects.count() == 1
    set_flag(True)
    clock.go(MONDAY + WEEK + timedelta(days=2))
    assert War.objects.count() == 1
    clock.go(MONDAY + 2 * WEEK)
    assert War.objects.count() == 2


def test_a_season_has_eight_wars_and_then_a_new_one_starts(db, clock):
    add_themes(3)
    for week in range(8):
        clock.go(MONDAY + week * WEEK)
    season = WarSeason.objects.get()
    assert season.ends_at == MONDAY + 8 * WEEK
    assert sorted(season.wars.values_list("number", flat=True)) == list(range(1, 9))
    clock.go(MONDAY + 8 * WEEK, runs=2)
    season.refresh_from_db()
    assert season.status == "finished"
    new = WarSeason.objects.get(status="active")
    assert (new.number, new.starts_at, new.wars.count()) == (2, MONDAY + 8 * WEEK, 1)


def test_no_new_war_while_the_last_one_has_no_results(war, clock, monkeypatch):
    enter_clans(war, big_clan(), big_clan())
    clock.go(SUNDAY)

    def broken(war_id, now):
        raise RuntimeError("database trouble")

    with monkeypatch.context() as patch:
        patch.setitem(schedule.STEPS, "review", broken)
        clock.go(MONDAY + WEEK)
    assert War.objects.count() == 1
    clock.go(MONDAY + WEEK + timedelta(minutes=5))
    assert War.objects.count() == 2


def test_themes_rotate_and_an_admin_can_choose(db, clock):
    first, second, third = add_themes(3)
    WarTheme.objects.create(title="Retired", is_active=False)
    used = []
    for week in range(5):
        if week == 1:
            schedule.choose_next_theme(second.pk)
            schedule.choose_next_theme(third.pk)
        clock.go(MONDAY + week * WEEK)
        used.append(War.objects.first().theme)
    assert used == [first, third, second, first, third]
    assert not WarTheme.objects.filter(is_next=True).exists()


def test_without_a_theme_nothing_opens_and_no_season_is_left_behind(db, clock):
    clock.go(MONDAY)
    assert not War.objects.exists()
    assert not WarSeason.objects.exists()


@pytest.mark.parametrize("count", [0, 1])
def test_too_few_clans_cancel_the_war(war, clock, count, django_capture_on_commit_callbacks):
    clans = [big_clan() for _ in range(count)]
    enter_clans(war, *clans)
    with django_capture_on_commit_callbacks(execute=True):
        clock.go(TUESDAY, runs=2)
    war.refresh_from_db()
    assert (war.status, WarMatch.objects.count()) == ("cancelled", 0)
    assert Notification.objects.filter(kind="war_cancelled").count() == count * 5
    clock.go(MONDAY + WEEK)
    assert War.objects.first().status == "registration"


def test_an_admin_can_cancel_a_war_once(war, clock, django_capture_on_commit_callbacks):
    enter_clans(war, big_clan(), big_clan())
    clock.go(TUESDAY)
    with django_capture_on_commit_callbacks(execute=True):
        assert schedule.cancel_war(war.pk)
        assert not schedule.cancel_war(war.pk)
    assert Notification.objects.filter(kind="war_cancelled").count() == 10
    clock.go(FRIDAY)
    war.refresh_from_db()
    assert war.status == "cancelled"
    # Not replaced within the same week either.
    clock.now = MONDAY + timedelta(hours=1)
    advance_wars_task()
    assert War.objects.count() == 1


def test_clans_suspended_or_disbanded_since_registering_are_not_matched(war, clock):
    clans = [big_clan() for _ in range(4)]
    enter_clans(war, *clans)
    disband_clan(clans[0])
    type(clans[1]).objects.filter(pk=clans[1].pk).update(status="suspended")
    clock.go(TUESDAY)
    match = WarMatch.objects.get()
    assert {match.clan_a_id, match.clan_b_id} == {clans[2].pk, clans[3].pk}


@pytest.mark.parametrize(
    ("gone", "expected"), [((0,), "b"), ((1,), "a"), ((0, 1), "draw"), ((), "draw")]
)
def test_the_opponent_of_a_disbanded_clan_wins(war, clock, gone, expected):
    enter_clans(war, big_clan(), big_clan())
    clock.go(TUESDAY)
    match = war.matches.select_related("clan_a", "clan_b").get()
    for side in gone:
        disband_clan((match.clan_a, match.clan_b)[side])
    clock.go(MONDAY + WEEK, runs=2)
    match.refresh_from_db()
    assert match.result == expected


def test_a_war_can_run_in_minutes(db, clock, settings):
    settings.WAR_REGISTRATION_MINUTES = settings.WAR_SUBMISSION_MINUTES = 2
    settings.WAR_VOTING_MINUTES = settings.WAR_REVIEW_MINUTES = 1
    add_themes()
    clock.go(MONDAY)
    war = War.objects.get()
    enter_clans(war, big_clan(), big_clan())
    clock.go(MONDAY + timedelta(minutes=6))
    assert list(War.objects.values_list("number", "status")) == [
        (2, "registration"),
        (1, "published"),
    ]


def test_the_schedule_says_when_the_next_war_opens(db, clock):
    add_themes()
    api = WarApi()
    assert api.get().json()["code"] == "no_current_war"
    # Due, and only waiting for the task.
    assert api.get("schedule").json()["next_opens_at"] == "2027-01-04T00:00:00Z"
    clock.go(MONDAY)
    body = api.get("schedule").json()
    assert body == {
        "server_time": "2027-01-04T00:00:00Z",
        "next_opens_at": "2027-01-11T00:00:00Z",
        "last_results_war_id": None,
    }


def test_seeding_themes_twice_adds_sixteen(db, capsys):
    call_command("seed_war_themes")
    call_command("seed_war_themes")
    assert WarTheme.objects.count() == 16
    assert "(16 created)" in capsys.readouterr().out


@pytest.mark.parametrize("path", ["current", "schedule", "1"])
def test_everything_is_off_with_the_flag(war, path):
    set_flag(False)
    assert WarApi().get(path).json()["code"] == "FEATURE_DISABLED"
