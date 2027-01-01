"""A whole war through the API, shortened to minutes, with only the task moving it on."""

from datetime import timedelta

import pytest

from apps.clans.tests.api_client import Api
from apps.clans.tests.factories import leader_of
from apps.media.tests.images import image_bytes
from apps.posts.models import Post
from apps.wars import calendar
from apps.wars.models import WarDuel, WarVote
from apps.wars.tasks import advance_wars_task
from apps.wars.tests.helpers import (
    MONDAY,
    WarApi,
    add_themes,
    big_clan,
    drawing_category,
    ready_upload,
    voter,
)
from apps.wars.vote_services import void_votes

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _minutes(settings):
    settings.WAR_REGISTRATION_MINUTES = 2
    settings.WAR_SUBMISSION_MINUTES = 3
    settings.WAR_VOTING_MINUTES = 3
    settings.WAR_REVIEW_MINUTES = 2
    settings.WAR_MIN_DUEL_VOTES = 3


def _choose(api, duel_id, choice):
    """Vote for this entry, on whichever side this voter sees it."""
    duel = WarDuel.objects.get(public_id=duel_id)
    shown = api.ballot().json()["duel"]
    assert shown["id"] == str(duel_id)
    image = (duel.entry_a if choice == "a" else duel.entry_b).blind_image_url
    side = "left" if shown["left"]["image_url"] == image else "right"
    assert api.vote(duel_id, side).status_code == 201


def test_from_registration_to_the_next_war(db, clock, fake_r2, settings):
    add_themes()
    drawing_category()
    strong, short = big_clan(slug="strong"), big_clan(slug="short")
    clock.now = start = calendar.next_opening(MONDAY + timedelta(minutes=1))

    def wait(minutes):
        """Time passes, and the task runs every half minute."""
        for _ in range(minutes * 2):
            clock.now += timedelta(seconds=30)
            advance_wars_task()

    advance_wars_task()
    war = WarApi().get().json()
    assert (war["status"], war["number"]) == ("registration", 1)
    for clan in (strong, short):
        assert WarApi(leader_of(clan)).register().status_code == 204
    wait(2)
    assert WarApi().get().json()["status"] == "submission"

    for clan, count in ((strong, 3), (short, 2)):
        for member in clan.memberships.select_related("user").order_by("pk")[:count]:
            upload = ready_upload(member.user)
            fake_r2.objects[upload.result_key] = image_bytes((300, 200), "WEBP")
            assert WarApi(member.user).enter(upload, title=f"By {clan.slug}").status_code == 204
    chosen = WarApi(leader_of(strong))
    ids = [entry["id"] for entry in chosen.entries()]
    assert chosen.choose(*reversed(ids)).status_code == 204
    wait(3)
    assert WarApi().get().json()["status"] == "voting"

    match = WarDuel.objects.first().match
    strong_side = "a" if match.clan_a_id == strong.pk else "b"
    voters = [voter() for _ in range(4)]
    for user in voters:
        api = WarApi(user)
        for left in (2, 1):  # the third duel has no opponent, so nobody is asked about it
            ballot = api.ballot().json()
            assert ballot["remaining"] == left
            _choose(api, ballot["duel"]["id"], strong_side) if left == 1 else api.vote(
                ballot["duel"]["id"], "left"
            )
        assert api.ballot().json() == {"duel": None, "remaining": 0}
    wait(3)
    assert WarApi().get().json()["status"] == "review"
    WarVote.objects.update(choice=strong_side)
    void_votes([WarVote.objects.filter(voter=voters[0]).first().pk], by=None, reason="Twice")

    wait(2)
    results = WarApi().get(f"{war['id']}/results").json()
    [shown] = results["matches"]
    assert shown["result"] == strong_side
    assert [duel["is_walkover"] for duel in shown["duels"]] == [False, False, True]
    counts = [duel[f"entry_{strong_side}"]["votes"] for duel in shown["duels"]]
    assert sorted(counts[:2]) == [3, 4]
    assert set(Post.objects.values_list("audience", flat=True)) == {"public"}
    table = WarApi().get("leaderboard").json()["items"]
    assert [(row["clan"]["slug"], row["vp"], row["duels_won"]) for row in table] == [
        ("strong", 3, 3),
        ("short", 0, 0),
    ]
    assert Api().get("short/wars").json()["items"][0]["outcome"] == "loss"
    # The copies are gone, and the next war is open.
    assert not [key for key in fake_r2.objects if key.startswith("wars/")]
    current = WarApi().get().json()
    assert (current["number"], current["status"]) == (2, "registration")
    assert clock.now == start + timedelta(minutes=10)
