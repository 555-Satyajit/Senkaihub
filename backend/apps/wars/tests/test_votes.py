from datetime import timedelta
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.clans.membership_services import add_member, leave_clan
from apps.clans.models import ClanEvent
from apps.clans.role_services import ban_user, kick_member
from apps.clans.services import create_clan
from apps.clans.tests.api_client import error
from apps.clans.tests.factories import add_user, leader_of
from apps.wars import ballot
from apps.wars.models import WarDuel, WarVote
from apps.wars.tests.helpers import FRIDAY, MONDAY, SUNDAY, TUESDAY, WarApi, add_votes, voter

pytestmark = pytest.mark.django_db

HOUR = timedelta(hours=1)


def vote_on_first(user):
    return WarApi(user).vote(WarDuel.objects.order_by("slot").first().public_id)


def test_left_and_right_reach_the_right_entry_in_both_orders(voting_war):
    orders = set()
    for _ in range(12):
        api = WarApi(user := voter())
        shown = api.ballot().json()["duel"]
        duel = WarDuel.objects.get(public_id=shown["id"])
        for side in ("left", "right"):
            WarVote.objects.filter(voter=user).delete()
            response = api.vote(shown["id"], side)
            assert (response.status_code, response.content) == (201, b"")
            vote = WarVote.objects.get(voter=user)
            entry = duel.entry_a if vote.choice == "a" else duel.entry_b
            assert entry.blind_image_url == shown[side]["image_url"]
            orders.add((side, vote.choice))
    assert len(orders) == 4


def test_a_vote_is_final_and_keeps_no_plain_address(voting_war):
    api = WarApi(user := voter())
    duel_id = api.ballot().json()["duel"]["id"]
    assert api.vote(duel_id, "left").status_code == 201
    assert error(api.vote(duel_id, "right")) == (409, "already_voted")
    vote = WarVote.objects.get()
    assert vote.choice == ballot.choice_of("left", user.pk, vote.duel_id)
    assert len(vote.ip_hash) == 32
    assert api.ballot().json()["remaining"] == 2


def test_a_voided_vote_still_counts_as_having_voted(voting_war):
    user = voter()
    assert vote_on_first(user).status_code == 201
    WarVote.objects.update(voided_at=FRIDAY)
    assert error(vote_on_first(user)) == (409, "already_voted")


def test_deleting_the_account_keeps_the_vote(voting_war):
    user = voter()
    vote_on_first(user)
    user.delete()
    assert WarVote.objects.get().voter is None


def test_votes_that_are_refused(voting_war, clock):
    api = WarApi(voter())
    assert error(api.vote(uuid4())) == (404, "duel_not_found")
    assert error(api.vote(uuid4(), "up")) == (422, "validation_error")
    assert error(vote_on_first(voter(trust_level=0))) == (403, "cannot_vote")
    assert error(vote_on_first(voter(onboarded_at=None))) == (403, "onboarding_required")
    clock.now = SUNDAY  # the task hasn't run yet
    assert error(vote_on_first(voter())) == (409, "voting_closed")


def test_sixty_votes_a_minute(voting_war):
    api = WarApi(voter())
    codes = [api.vote(uuid4()).status_code for _ in range(61)]
    assert codes == [404] * 60 + [429]


def _history(clan, clock, name):
    """Make somebody with this history, around the moment registration closed."""
    boss = leader_of(clan)
    user = voter(username="wanderer")
    if name == "member":
        return add_user(clan, trust_level=1)
    if name == "joined_before_left_after":
        clock.now = TUESDAY - HOUR
        add_member(clan, user)
        clock.now = TUESDAY + HOUR
        leave_clan(user, clan.slug)
    elif name == "joined_before_kicked_after":
        clock.now = TUESDAY - HOUR
        add_member(clan, user)
        clock.now = TUESDAY + HOUR
        kick_member(boss, clan.slug, user.username)
    elif name == "joined_later_and_still_there":
        clock.now = TUESDAY + HOUR
        add_member(clan, user)
    elif name == "left_before":
        clock.now = MONDAY + HOUR
        add_member(clan, user)
        clock.now = TUESDAY - HOUR
        leave_clan(user, clan.slug)
    elif name == "came_and_went_after":
        clock.now = TUESDAY + HOUR
        add_member(clan, user)
        clock.now = TUESDAY + 2 * HOUR
        leave_clan(user, clan.slug)
    elif name == "banned_without_ever_joining":
        clock.now = MONDAY + HOUR
        ban_user(boss, clan.slug, user.username)
    elif name == "founder_who_left":
        clock.now = MONDAY
        ClanEvent.objects.create(clan=clan, kind="created", actor=user)
    clock.now = FRIDAY
    return user


@pytest.mark.parametrize("side", ["alpha", "beta"])
@pytest.mark.parametrize(
    ("history", "allowed"),
    [
        ("member", False),
        ("joined_before_left_after", False),
        ("joined_before_kicked_after", False),
        ("joined_later_and_still_there", False),
        ("founder_who_left", False),
        ("left_before", True),
        ("came_and_went_after", True),
        ("banned_without_ever_joining", True),
        ("stranger", True),
    ],
)
def test_clan_members_cannot_vote_now_or_back_then(
    voting_war, request, clock, side, history, allowed
):
    user = _history(request.getfixturevalue(side), clock, history)
    assert WarApi(user).ballot().json()["remaining"] == (3 if allowed else 0)
    response = vote_on_first(user)
    if allowed:
        assert response.status_code == 201
    else:
        assert error(response) == (403, "cannot_vote")


@pytest.mark.usefixtures("clan_focus")
def test_creating_a_clan_records_what_voting_needs(db):
    user = voter()
    clan = create_clan(user, name="New Crew", tag="NEW")
    assert ClanEvent.objects.filter(clan=clan, kind="created", actor=user).exists()


@pytest.fixture
def admin_client(db):
    client = Client()
    client.force_login(get_user_model().objects.create_superuser("root", "root@x.test", "pw"))
    return client


def test_admins_see_groups_and_void_with_a_reason(voting_war, admin_client):
    duel = WarDuel.objects.order_by("slot").first()
    add_votes(duel, a=3, ip_hash="f00dcafe" * 4)
    add_votes(duel, b=1, ip_hash="beef" * 8)
    page = admin_client.get("/admin/wars/warvote/").content.decode()
    assert page.count("3 votes (f00dca)") == 3
    assert "1 votes" not in page

    ids = list(WarVote.objects.filter(choice="a").values_list("pk", flat=True))
    data = {"action": "void", "_selected_action": ids}
    admin_client.post("/admin/wars/warvote/", data)
    assert not WarVote.objects.exclude(voided_at=None).exists()
    admin_client.post("/admin/wars/warvote/", {**data, "reason": "One person"})
    voided = WarVote.objects.exclude(voided_at=None)
    assert voided.count() == 3
    assert {(v.void_reason, v.voided_by.username) for v in voided} == {("One person", "root")}

    duels = admin_client.get("/admin/wars/warduel/")
    shown = duels.context["cl"].result_list.get(pk=duel.pk)
    assert (shown.count_a, shown.count_b, shown.count_voided) == (0, 1, 3)


@pytest.mark.parametrize("model", ["war", "warmatch", "warentry", "warregistration", "warseason"])
def test_the_other_admin_pages_open(voting_war, admin_client, model):
    assert admin_client.get(f"/admin/wars/{model}/").status_code == 200
