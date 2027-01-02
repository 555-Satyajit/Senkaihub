"""Real simultaneous requests. SQLite ignores select_for_update, so these need Postgres."""

from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from time import monotonic, sleep
from uuid import uuid4

import pytest
from django.db import connection, transaction
from django.http import HttpResponse
from django.utils import timezone

from apps.chat.models import ChatMessage
from apps.chat.tests.helpers import ChatApi, main_room, make_room
from apps.clans.models import Clan, ClanApplication, ClanInvite, ClanMembership
from apps.clans.role_services import transfer_leadership
from apps.clans.succession_services import replace_inactive_leaders
from apps.clans.tests.api_client import Api
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.notifications.models import Notification
from apps.posts.models import Post
from apps.posts.services import delete_post
from apps.posts.tests.factories import PostFactory
from apps.tracker.models import UserProgress
from apps.tracker.tests.api_client import TrackerApi
from apps.tracker.tests.factories import SeriesFactory
from apps.users.tests.factories import UserFactory
from apps.wars import results, schedule
from apps.wars.models import (
    ClanSeasonStanding,
    War,
    WarDuel,
    WarEntry,
    WarSeason,
    WarTheme,
    WarVote,
)
from apps.wars.tests.helpers import (
    MONDAY,
    TUESDAY,
    WarApi,
    add_entry,
    add_themes,
    add_votes,
    big_clan,
    drawing_category,
    enter_clans,
    opponents,
    ready_upload,
    voter,
)

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(connection.vendor != "postgresql", reason="needs Postgres' row locks"),
]


def _rounds() -> Iterator[None]:
    """Run a race a few times, because which thread wins varies. Each round starts without clans.

    A loop, not parametrize: emptying the whole database after every round takes far longer.
    """
    for _ in range(4):
        Clan.objects.all().delete()
        yield


def _together(*calls: Callable) -> list[str]:
    """Send the requests at the same moment; returns each one's error code or status, sorted."""
    barrier = Barrier(len(calls))

    def run(call):
        barrier.wait(timeout=10)
        try:
            response = call()
        finally:
            connection.close()
        body = response.json() if response.content else {}
        return body.get("code") or str(response.status_code)

    with ThreadPoolExecutor(len(calls)) as pool:
        return sorted(pool.map(run, calls))


def _join(user, clan):
    api = Api(user)  # signs in now, before the race
    return lambda: api.post(f"{clan.slug}/join")


def _leave(user, clan):
    api = Api(user)
    return lambda: api.post(f"{clan.slug}/leave")


def _create(user, name, tag):
    api = Api(user)
    return lambda: api.post(data={"name": name, "tag": tag})


def _accept(application):
    officer, slug = Api(leader_of(application.clan)), application.clan.slug
    return lambda: officer.post(f"{slug}/applications/{application.id}/accept")


def _transfer(user, clan, target):
    api = Api(user)
    return lambda: api.post(f"{clan.slug}/transfer", {"username": target.username})


def _promote(user, clan, target):
    api, path = Api(user), f"{clan.slug}/members/{target.username}"
    return lambda: api.patch(path, {"role": "co_leader"})


def _pin(user, clan, post):
    api = Api(user)
    return lambda: api.put(f"{clan.slug}/posts/{post.public_id}/pin")


def _use_invite(user, invite):
    api = Api(user)
    return lambda: api.post(f"invites/{invite.code}/accept")


def _save_progress(user, series, unit):
    api = TrackerApi(user)
    return lambda: api.save(series.pk, unit)


def _import_list(user, series, unit):
    api = TrackerApi(user)
    return lambda: api.import_list({series.pk: unit})


def _open_vault(user, clan, series):
    api = Api(user)
    return lambda: api.post(f"{clan.slug}/vaults", {"series_id": series.pk})


def _send(user, room, client_id):
    api = ChatApi(user)
    return lambda: api.send(room.pk, "hi", client_id)


def _make_room(user, clan, name):
    api = ChatApi(user)
    return lambda: api.create_room(clan, name)


def _run_succession() -> HttpResponse:
    replace_inactive_leaders()
    return HttpResponse()


def _check_consistent():
    for clan in Clan.objects.exclude(status="disbanded"):
        assert clan.member_count == clan.memberships.count()
        assert clan.memberships.filter(role="leader").count() == 1


@pytest.mark.usefixtures("clan_focus")
def test_one_user_creating_two_clans():
    for _ in _rounds():
        user = UserFactory(trust_level=1)
        results = _together(_create(user, "Alpha", "AAA"), _create(user, "Beta", "BBB"))
        assert results == ["201", "already_in_clan"]
        assert Clan.objects.count() == ClanMembership.objects.count() == 1


@pytest.mark.usefixtures("clan_focus")
@pytest.mark.parametrize(
    ("name", "tag", "expected"),
    [
        ("ALPHA ONE", "BBB", "name_taken"),
        ("Beta", "aaa", "tag_taken"),
        ("Alpha-One", "BBB", "201"),  # only the slug collides, so it gets another
    ],
)
def test_two_users_wanting_the_same_names(name, tag, expected):
    for _ in _rounds():
        first, second = UserFactory.create_batch(2, trust_level=1)
        results = _together(_create(first, "Alpha One", "AAA"), _create(second, name, tag))
        assert results == sorted(["201", expected])


def test_two_joins_for_the_last_place(settings):
    settings.CLAN_MAX_MEMBERS = 50
    crowd = UserFactory.create_batch(48)
    for _ in _rounds():
        clan = make_clan(join_policy="open")
        ClanMembership.objects.bulk_create(ClanMembership(clan=clan, user=user) for user in crowd)
        Clan.objects.update(member_count=49)
        results = _together(*(_join(user, clan) for user in UserFactory.create_batch(2)))
        assert results == ["200", "clan_full"]
        clan.refresh_from_db()
        assert clan.member_count == clan.memberships.count() == 50


def test_one_user_joining_two_clans():
    for _ in _rounds():
        user = UserFactory()
        clans = [make_clan(join_policy="open") for _ in range(2)]
        assert _together(*(_join(user, clan) for clan in clans)) == ["200", "already_in_clan"]
        assert ClanMembership.objects.filter(user=user).count() == 1
        _check_consistent()


def test_joining_one_clan_while_another_accepts():
    for _ in _rounds():
        user = UserFactory()
        application = ClanApplication.objects.create(clan=make_clan(), user=user)
        results = _together(_join(user, make_clan(join_policy="open")), _accept(application))
        # The join closes the application too, so the officer may hear either.
        assert results in (["200", "already_in_clan"], ["200", "application_closed"])
        assert ClanMembership.objects.filter(user=user).count() == 1
        assert not ClanApplication.objects.filter(status="pending").exists()
        _check_consistent()


def test_creating_a_clan_while_another_accepts():
    for _ in _rounds():
        user = UserFactory(trust_level=1)
        application = ClanApplication.objects.create(clan=make_clan(), user=user)
        results = _together(_create(user, "Alpha", "AAA"), _accept(application))
        assert results in (
            ["200", "already_in_clan"],
            ["201", "already_in_clan"],
            ["201", "application_closed"],
        )
        assert ClanMembership.objects.filter(user=user).count() == 1
        _check_consistent()


def test_applications_to_different_clans_share_one_limit():
    for _ in _rounds():
        user = UserFactory()
        for _ in range(2):
            ClanApplication.objects.create(clan=make_clan(), user=user)
        results = _together(_join(user, make_clan()), _join(user, make_clan()))
        assert results == ["201", "too_many_applications"]
        assert ClanApplication.objects.filter(status="pending").count() == 3


def test_someone_joins_while_the_only_member_leaves():
    for _ in _rounds():
        clan = make_clan(join_policy="open")
        results = _together(_join(UserFactory(), clan), _leave(leader_of(clan), clan))
        assert results in (["200", "leader_must_transfer"], ["204", "clan_not_found"])
        _check_consistent()


def test_one_member_leaving_twice():
    for _ in _rounds():
        clan = make_clan()
        user = add_user(clan)
        assert _together(_leave(user, clan), _leave(user, clan)) == ["204", "not_a_member"]
        _check_consistent()


def test_two_transfers():
    for _ in _rounds():
        clan = make_clan()
        leader, targets = leader_of(clan), [add_user(clan), add_user(clan)]
        results = _together(*(_transfer(leader, clan, target) for target in targets))
        assert results == ["200", "insufficient_role"]
        _check_consistent()


def test_transfer_to_someone_who_is_leaving():
    for _ in _rounds():
        clan = make_clan()
        leader, target = leader_of(clan), add_user(clan)
        results = _together(_transfer(leader, clan, target), _leave(target, clan))
        # Left first, or became the leader first and so has to hand it over before leaving.
        assert results in (["204", "member_not_found"], ["200", "leader_must_transfer"])
        _check_consistent()


def test_two_promotions_for_the_last_seat(settings):
    settings.CLAN_MAX_CO_LEADERS = 1
    for _ in _rounds():
        clan = make_clan()
        leader, targets = leader_of(clan), [add_user(clan), add_user(clan)]
        assert _together(*(_promote(leader, clan, target) for target in targets)) == [
            "200",
            "role_full",
        ]
        assert clan.memberships.filter(role="co_leader").count() == 1


def test_two_pins_for_the_last_place():
    for _ in _rounds():
        clan = make_clan()
        leader, officer = leader_of(clan), add_user(clan, "officer")
        for _ in range(2):
            PostFactory(author=leader, clan=clan, clan_pinned_at=timezone.now())
        posts = [PostFactory(author=leader, clan=clan) for _ in range(2)]
        results = _together(_pin(leader, clan, posts[0]), _pin(officer, clan, posts[1]))
        assert results == ["204", "too_many_pins"]
        assert clan.posts.filter(clan_pinned_at__isnull=False).count() == 3


def test_two_people_on_a_one_use_invite():
    for round_number, _ in enumerate(_rounds()):
        clan = make_clan(join_policy="invite")
        invite = ClanInvite.objects.create(
            clan=clan,
            code=f"code-{round_number}",
            expires_at=timezone.now() + timedelta(days=1),
            max_uses=1,
        )
        results = _together(*(_use_invite(user, invite) for user in UserFactory.create_batch(2)))
        assert results == ["200", "invite_expired"]
        invite.refresh_from_db()
        assert invite.uses == 1
        assert clan.memberships.count() == 2
        _check_consistent()


def test_two_first_saves_of_progress():
    for _ in _rounds():
        user, series = UserFactory(), SeriesFactory()
        results = _together(_save_progress(user, series, 3), _save_progress(user, series, 5))
        assert results == ["200", "200"]
        assert UserProgress.objects.get(user=user, series=series).unit in (3, 5)


def test_an_import_beside_a_change_by_hand():
    for _ in _rounds():
        user, series = UserFactory(), SeriesFactory()
        UserProgress.objects.create(user=user, series=series, unit=1)
        results = _together(_import_list(user, series, 5), _save_progress(user, series, 8))
        assert results == ["200", "200"]
        # Whoever is first, the import must not take it below what was entered by hand.
        assert UserProgress.objects.get(user=user, series=series).unit == 8


def test_two_people_opening_the_same_vault():
    for _ in _rounds():
        clan, series = make_clan(), SeriesFactory()
        openers = [leader_of(clan), add_user(clan, "co_leader")]
        results = _together(*(_open_vault(user, clan, series) for user in openers))
        assert results == ["201", "vault_exists"]
        assert clan.vaults.count() == 1


def test_replacing_an_inactive_leader_while_they_hand_over():
    for _ in _rounds():
        clan = make_clan(UserFactory(last_active_at=timezone.now() - timedelta(days=60)))
        leader, target = leader_of(clan), add_user(clan)
        add_user(clan, "co_leader")
        results = _together(_transfer(leader, clan, target), _run_succession)
        # Whoever is second finds that the clan already has another, active leader.
        assert results in (["200", "200"], ["200", "insufficient_role"])
        assert leader_of(clan) != leader
        _check_consistent()


def test_the_same_message_sent_twice_at_once():
    for _ in _rounds():
        clan = make_clan()
        room, user, client_id = main_room(clan), leader_of(clan), uuid4()
        calls = [_send(user, room, client_id) for _ in range(4)]
        assert _together(*calls) == ["200"] * 4
        assert ChatMessage.objects.filter(room=room).count() == 1


def test_the_same_client_id_in_two_rooms_at_once():
    for _ in _rounds():
        clan = make_clan()
        user, client_id = leader_of(clan), uuid4()
        rooms = [main_room(clan), make_room(clan)]
        assert _together(*(_send(user, room, client_id) for room in rooms)) == [
            "200",
            "client_id_used",
        ]


def test_paging_while_two_people_send_misses_nothing(settings):
    """A reader that always asks for what is after the last id it has seen."""
    settings.CHAT_RATE_MESSAGES = 1000
    clan = make_clan()
    room = main_room(clan)
    senders, reader = [leader_of(clan), add_user(clan)], ChatApi(add_user(clan))
    each = 40

    def send_many(user):
        api = ChatApi(user)
        try:
            return [api.send(room.pk, f"{n}").json()["id"] for n in range(each)]
        finally:
            connection.close()

    seen: list[int] = []

    def read_new():
        page = reader.messages(room.pk, after=seen[-1] if seen else 0).json()
        seen.extend(item["id"] for item in page["items"])
        return page["has_more"]

    with ThreadPoolExecutor(len(senders)) as pool:
        jobs = [pool.submit(send_many, user) for user in senders]
        while not all(job.done() for job in jobs):
            read_new()
        sent = sorted(pk for job in jobs for pk in job.result())
    while read_new():
        pass
    assert len(sent) == each * len(senders)
    assert seen == sent


def test_a_message_waits_for_the_one_before_it():
    """Not a race: the first isn't committed yet when the second is sent, every time."""
    clan = make_clan()
    room, first, second = main_room(clan), leader_of(clan), add_user(clan)
    api = ChatApi(second)

    def send():
        try:
            return api.send(room.pk, "second").json()["id"]
        finally:
            connection.close()

    with ThreadPoolExecutor(1) as pool:
        with transaction.atomic():
            earlier = ChatApi(first).send(room.pk, "first").json()["id"]
            job = pool.submit(send)
            _wait_until_blocked_by_us()
            assert not job.done()
        assert job.result(timeout=10) > earlier


def test_two_people_making_the_last_room(settings):
    settings.CHAT_MAX_EXTRA_ROOMS = 1
    for _ in _rounds():
        clan = make_clan()
        main_room(clan)
        people = [leader_of(clan), add_user(clan, "co_leader")]
        calls = [_make_room(user, clan, f"room-{n}") for n, user in enumerate(people)]
        assert _together(*calls) == ["201", "too_many_rooms"]
        assert clan.chat_rooms.filter(is_main=False).count() == 1


def _wait_until_blocked_by_us(timeout: float = 10) -> None:
    """Return once another connection waits for a lock that this one holds."""
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_locks"
                " WHERE NOT granted AND pg_backend_pid() = ANY(pg_blocking_pids(pid)))"
            )
            if cursor.fetchone()[0]:
                return
        sleep(0.02)
    raise AssertionError("Nothing waited for our lock")


def test_replacing_a_leader_waits_for_a_handover_in_progress():
    """Not a race: the job starts while the handover isn't committed yet, every time."""
    clan = make_clan(UserFactory(last_active_at=timezone.now() - timedelta(days=60)))
    target = add_user(clan, "co_leader")  # whom the job would pick too

    def replace() -> int:
        try:
            return replace_inactive_leaders()
        finally:
            connection.close()

    with ThreadPoolExecutor(1) as pool:
        with transaction.atomic():
            transfer_leadership(leader_of(clan), clan.slug, target.username)
            job = pool.submit(replace)
            _wait_until_blocked_by_us()
        assert job.result(timeout=10) == 0
    assert leader_of(clan) == target
    assert clan.events.filter(kind="leader_changed").count() == 1
    _check_consistent()


def _advance(now):
    """One worker's run of the war task."""

    def run() -> HttpResponse:
        schedule.advance_wars(now)
        return HttpResponse()

    return run


def _wars_gone():
    War.objects.all().delete()
    WarSeason.objects.all().delete()


def test_two_workers_opening_a_war():
    for _ in _rounds():
        _wars_gone()
        add_themes(3)
        assert _together(*[_advance(MONDAY)] * 3) == ["200"] * 3
        assert (War.objects.count(), WarSeason.objects.count()) == (1, 1)
        # One theme was used, not one per worker.
        assert WarTheme.objects.filter(last_used_at__isnull=False).count() == 1
        _wars_gone()
        WarTheme.objects.all().delete()


def test_two_workers_matching_clans():
    add_themes()
    for _ in _rounds():
        _wars_gone()
        war = schedule.open_war(MONDAY)
        clans = [big_clan() for _ in range(5)]
        enter_clans(war, *clans)
        assert _together(*[_advance(TUESDAY)] * 2) == ["200"] * 2
        pairs = opponents(war)
        assert war.matches.count() == len(pairs) == 3
        assert sorted(pk for pair in pairs for pk in pair) == [clan.pk for clan in clans]


def _war_between(*clans) -> War:
    """A war that takes entries right now, whatever day it is."""
    _wars_gone()
    WarTheme.objects.all().delete()
    add_themes()
    war = schedule.open_war(MONDAY)
    enter_clans(war, *clans)
    schedule.advance_war(war.pk, TUESDAY)
    now = timezone.now()
    War.objects.filter(pk=war.pk).update(
        registration_closes_at=now,
        submissions_close_at=now + timedelta(days=1),
        voting_closes_at=now + timedelta(days=2),
        results_at=now + timedelta(days=3),
    )
    war.refresh_from_db()
    return war


def _enter(user):
    api, upload = WarApi(user), ready_upload(user)
    return lambda: api.enter(upload)


def test_two_entries_by_one_artist():
    drawing_category()
    for _ in _rounds():
        alpha = big_clan()
        _war_between(alpha, big_clan())
        artist = leader_of(alpha)
        assert _together(_enter(artist), _enter(artist)) == ["204", "already_entered"]
        assert WarEntry.objects.count() == 1


def test_two_workers_closing_submissions(fake_r2):
    for _ in _rounds():
        clans = [big_clan(), big_clan()]
        war = _war_between(*clans)
        for clan in clans * 3:
            add_entry(war, clan, r2=fake_r2)
        for key in [key for key in fake_r2.objects if key.startswith("wars/")]:
            fake_r2.delete(key)
        assert _together(*[_advance(war.submissions_close_at)] * 2) == ["200"] * 2
        war.refresh_from_db()
        assert (war.status, WarDuel.objects.count()) == ("voting", 3)
        # Each drawing has one copy, and no second one was left behind in the storage.
        copies = set(WarEntry.objects.values_list("blind_image_url", flat=True))
        stored = {f"https://media.test/{k}" for k in fake_r2.objects if k.startswith("wars/")}
        assert len(copies) == 6
        assert copies == stored


def test_a_lineup_change_beside_a_withdrawal():
    for _ in _rounds():
        alpha = big_clan()
        war = _war_between(alpha, big_clan())
        first, second = add_entry(war, alpha), add_entry(war, alpha)
        WarEntry.objects.filter(pk=first.pk).update(slot=1)
        boss, artist = WarApi(leader_of(alpha)), WarApi(first.artist)
        results = _together(lambda b=boss, a=(second, first): b.choose(*a), artist.take_back)
        assert results in (["204", "204"], ["204", "invalid_lineup"])
        assert list(WarEntry.objects.values_list("pk", flat=True)) == [second.pk]
        post = first.post
        post.refresh_from_db()
        assert (post.audience, post.clan_id) == ("clan", None)


def test_two_votes_by_one_person(fake_r2):
    for _ in _rounds():
        clans = [big_clan(), big_clan()]
        war = _war_between(*clans)
        for clan in clans:
            add_entry(war, clan, r2=fake_r2)
        War.objects.filter(pk=war.pk).update(submissions_close_at=timezone.now())
        schedule.advance_war(war.pk, timezone.now())
        duel, api = WarDuel.objects.get(slot=1), WarApi(voter())
        results = _together(
            lambda a=api, d=duel: a.vote(d.public_id, "left"),
            lambda a=api, d=duel: a.vote(d.public_id, "right"),
        )
        assert results == ["201", "already_voted"]
        assert WarVote.objects.count() == 1


def test_two_workers_publishing_while_an_admin_recalculates(fake_r2):
    for _ in _rounds():
        clans = [big_clan(), big_clan()]
        war = _war_between(*clans)
        for clan in clans:
            add_entry(war, clan, r2=fake_r2)
        schedule.advance_wars(war.voting_closes_at)
        add_votes(WarDuel.objects.get(slot=1), a=11)

        def recalculate(pk=war.pk):
            results.recalculate(pk)
            return HttpResponse()

        publishing = [_advance(war.results_at)] * 2
        assert _together(*publishing, recalculate) == ["200"] * 3
        war.refresh_from_db()
        assert war.status == "published"
        points = ClanSeasonStanding.objects.values_list("vp", flat=True)
        assert sorted(points) == [0, 3]
        told = Notification.objects.filter(kind="war_result")
        assert told.count() == sum(clan.memberships.count() for clan in clans)
        assert set(Post.objects.values_list("audience", flat=True)) == {"public"}
        Post.objects.all().delete()


def test_deleting_a_fighting_drawing_while_its_war_publishes(fake_r2):
    """Not a race: the artist holds the post's lock when publishing starts, every time."""
    alpha, beta = big_clan(), big_clan()
    war = _war_between(alpha, beta)
    entry, _ = (add_entry(war, clan, r2=fake_r2) for clan in (alpha, beta))
    schedule.advance_wars(war.voting_closes_at)

    def publish():
        try:
            schedule.advance_wars(war.results_at)
        finally:
            connection.close()

    with ThreadPoolExecutor(1) as pool:
        with transaction.atomic():
            Post.objects.select_for_update().get(pk=entry.post_id)
            job = pool.submit(publish)
            _wait_until_blocked_by_us()
            delete_post(entry.artist, entry.post.public_id)
        job.result(timeout=10)
    war.refresh_from_db()
    assert war.status == "published"
    assert not Post.objects.filter(pk=entry.post_id).exists()
    # It was gone before the results were counted, so the other drawing won.
    points = dict(ClanSeasonStanding.objects.values_list("clan", "vp"))
    assert points == {alpha.pk: 0, beta.pk: 3}
