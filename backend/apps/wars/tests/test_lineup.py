import pytest

from apps.clans.models import Clan
from apps.clans.tests.api_client import error
from apps.clans.tests.factories import add_user, leader_of
from apps.posts.models import Post
from apps.users.models import User
from apps.wars.models import WarDuel, WarEntry
from apps.wars.tests.helpers import FRIDAY, WEEK, WarApi, add_entry, big_clan, enter_clans

pytestmark = pytest.mark.django_db


@pytest.fixture
def boss(alpha):
    return WarApi(leader_of(alpha))


@pytest.fixture
def entries(open_war, alpha, fake_r2):
    return [add_entry(open_war, alpha, r2=fake_r2) for _ in range(4)]


def slots() -> dict[int, int]:
    return dict(WarEntry.objects.exclude(slot=None).values_list("slot", "pk"))


def fighters(clan) -> list[int | None]:
    """The clan's entry in each duel, in slot order."""
    duels = WarDuel.objects.select_related("match").order_by("slot")
    return [d.entry_a_id if d.match.clan_a_id == clan.pk else d.entry_b_id for d in duels]


def test_a_manager_chooses_and_reorders(boss, entries):
    a, b, c, _ = entries
    assert boss.choose(a, b, c).status_code == 204
    assert slots() == {1: a.pk, 2: b.pk, 3: c.pk}
    assert boss.choose(b, a).status_code == 204  # swapped, and one place left open
    assert slots() == {1: b.pk, 2: a.pk}


@pytest.mark.parametrize("pick", [[], [0, 0], [0, 1, 2, 3], [0, "foreign"], [2**70]])
def test_invalid_lineups_change_nothing(boss, entries, open_war, beta, pick):
    assert boss.choose(entries[0]).status_code == 204
    foreign = add_entry(open_war, beta)
    ids = [foreign if n == "foreign" else entries[n] if n in range(4) else n for n in pick]
    assert error(boss.choose(*ids)) == (400, "invalid_lineup")
    assert slots() == {1: entries[0].pk}


@pytest.mark.parametrize("status", ["held", "excluded"])
def test_held_and_excluded_entries_take_no_slot(boss, entries, status):
    Post.objects.filter(pk=entries[0].post_id).update(apex_status=status)
    response = boss.choose(entries[0])
    assert error(response) == (400, "invalid_lineup")
    # The reason is for admins; the artist isn't told about it anywhere else either.
    assert status not in response.content.decode()


@pytest.mark.parametrize("role", ["member", "officer"])
def test_other_roles_cannot_choose(alpha, entries, role):
    assert error(WarApi(add_user(alpha, role)).choose(entries[0])) == (403, "insufficient_role")


def test_clans_that_may_not_choose(open_war, boss, entries, alpha):
    outsider = WarApi(leader_of(big_clan()))
    assert error(outsider.choose(entries[0])) == (409, "clan_not_in_war")
    Clan.objects.filter(pk=alpha.pk).update(status="suspended")
    assert error(boss.choose(entries[0])) == (403, "clan_suspended")


def test_without_a_lineup_the_earliest_entries_fight(open_war, entries, alpha, beta, clock):
    clock.go(FRIDAY, runs=2)
    assert fighters(alpha) == [entry.pk for entry in entries[:3]]
    assert fighters(beta) == [None] * 3


def test_gaps_are_filled_around_the_choice(boss, entries, alpha, clock):
    a, b, c, d = entries
    boss.choose(d)
    clock.go(FRIDAY)
    assert fighters(alpha) == [d.pk, a.pk, b.pk]


def test_eligibility_is_checked_again_at_the_end(boss, entries, alpha, clock):
    a, b, c, d = entries
    boss.choose(b, c, d)
    Post.objects.filter(pk=b.post_id).update(apex_status="held")
    User.objects.filter(pk=c.artist_id).update(apex_banned_until=FRIDAY + WEEK)
    clock.go(FRIDAY)
    assert fighters(alpha) == [a.pk, None, d.pk]
    assert slots() == {1: a.pk, 3: d.pk}


def test_an_entry_whose_post_went_after_the_deadline_is_replaced(boss, entries, alpha, clock):
    boss.choose(*entries[:3])
    clock.now = FRIDAY
    entries[1].post.delete()
    clock.go(FRIDAY)
    assert fighters(alpha) == [entries[0].pk, entries[3].pk, entries[2].pk]


def test_a_duel_survives_its_post(entries, alpha, clock):
    clock.go(FRIDAY)
    entries[0].post.delete()
    assert fighters(alpha)[0] == entries[0].pk
    assert WarEntry.objects.get(pk=entries[0].pk).post is None


def test_fewer_than_three_entries(open_war, alpha, beta, clock, fake_r2):
    one = add_entry(open_war, alpha, r2=fake_r2)
    two = [add_entry(open_war, beta, r2=fake_r2) for _ in range(2)]
    clock.go(FRIDAY)
    assert fighters(alpha) == [one.pk, None, None]
    assert fighters(beta) == [two[0].pk, two[1].pk, None]


def test_a_bye_has_no_duels(war, clock, alpha, beta, fake_r2):
    enter_clans(war, alpha, beta, big_clan())
    clock.go(FRIDAY)
    assert WarDuel.objects.count() == 3
