import pytest

from apps.wars import matching
from apps.wars.models import War, WarMatch
from apps.wars.tests.helpers import MONDAY, TUESDAY, WEEK, big_clan, enter_clans, opponents

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(("count", "matches", "byes"), [(2, 1, 0), (3, 1, 1), (9, 4, 1)])
def test_every_clan_is_matched_once(war, clock, count, matches, byes):
    clans = [big_clan() for _ in range(count)]
    enter_clans(war, *clans)
    clock.go(TUESDAY, runs=2)
    pairs = opponents(war)
    assert sum(len(pair) == 2 for pair in pairs) == matches
    assert sum(len(pair) == 1 for pair in pairs) == byes
    assert sorted(pk for pair in pairs for pk in pair) == sorted(clan.pk for clan in clans)


def test_clans_are_ranked_by_points_and_neighbours_meet():
    points = {1: 9, 2: 7, 3: 4, 4: 1}
    ranked = matching.rank_clans([4, 2, 3, 1], points)
    assert ranked == [1, 2, 3, 4]
    assert matching.pair_neighbours(ranked, {}) == [(1, 2), (3, 4)]


def test_equal_clans_are_shuffled():
    orders = {tuple(matching.rank_clans(range(6), {})) for _ in range(30)}
    assert len(orders) > 1


def test_the_bye_goes_to_the_lowest_clan_without_one():
    ranked = [1, 2, 3, 4, 5]
    assert matching.take_bye(ranked, {5, 4}) == 3
    assert ranked == [1, 2, 4, 5]
    assert matching.take_bye([1, 2], {1}) is None
    assert matching.take_bye([1, 2, 3], {1, 2, 3}) == 3


@pytest.mark.parametrize(
    ("ranked", "last", "expected"),
    [
        ([1, 2, 3, 4], {1: 2, 2: 1}, [(1, 3), (2, 4)]),
        # The last two met last week, so they swap with the pair before.
        ([1, 2, 3, 4], {3: 4, 4: 3}, [(1, 3), (2, 4)]),
        ([1, 2], {1: 2, 2: 1}, [(1, 2)]),  # no other choice
    ],
)
def test_last_weeks_match_is_not_repeated(ranked, last, expected):
    assert matching.pair_neighbours(ranked, last) == expected


def test_a_rematch_is_avoided_from_one_week_to_the_next(war, clock):
    clans = [big_clan() for _ in range(4)]
    enter_clans(war, *clans)
    clock.go(TUESDAY)
    clock.go(MONDAY + WEEK)
    second = War.objects.first()
    enter_clans(second, *clans)
    clock.go(TUESDAY + WEEK)
    assert len(opponents(second)) == 2
    assert not opponents(war) & opponents(second)


def test_nobody_gets_a_second_bye_before_everyone_had_one(war, clock):
    clans = [big_clan() for _ in range(3)]
    for week in range(3):
        current = War.objects.first()
        enter_clans(current, *clans)
        clock.go(TUESDAY + week * WEEK)
        clock.go(MONDAY + (week + 1) * WEEK)
    byes = WarMatch.objects.filter(clan_b__isnull=True).values_list("clan_a", flat=True)
    assert sorted(byes) == sorted(clan.pk for clan in clans)
