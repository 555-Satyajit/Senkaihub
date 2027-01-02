"""What is published, to whom, and that publishing never breaks the action behind it."""

from datetime import timedelta

import pytest
from django.db import transaction
from django.utils import timezone

from apps.clans import membership_services, role_services
from apps.clans.services import create_clan
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.posts import shard_store
from apps.realtime.publisher import publish, user_channel
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def run(published, django_capture_on_commit_callbacks):
    """Runs an action as its own transaction; returns what it published."""

    def act(action, *args, **kwargs):
        published.clear()
        with django_capture_on_commit_callbacks(execute=True):
            action(*args, **kwargs)
        return published()

    return act


def _closed(*users):
    return sorted((user_channel(user.pk), "access_changed", {}) for user in users)


def _access(events):
    return sorted(event for event in events if event[1] == "access_changed")


def test_joining_leaving_and_removal(run):
    clan = make_clan(join_policy="open")
    leader = leader_of(clan)
    joiner, leaver, kicked, banned = UserFactory(), *(add_user(clan) for _ in range(3))
    assert _access(run(membership_services.add_member, clan, joiner)) == _closed(joiner)
    assert _access(run(membership_services.leave_clan, leaver, clan.slug)) == _closed(leaver)
    # First of all events, before the notification, so that nothing else can slip in between.
    events = run(role_services.kick_member, leader, clan.slug, kicked.username)
    assert events[0] == _closed(kicked)[0]
    assert _access(run(role_services.ban_user, leader, clan.slug, banned.username)) == _closed(
        banned
    )


def test_disbanding_closes_every_members_streams(run):
    clan = make_clan()
    members = [leader_of(clan), add_user(clan), add_user(clan)]
    events = run(membership_services.disband_clan, clan)
    assert sorted(events[:3]) == _closed(*members)


@pytest.mark.usefixtures("clan_focus")
def test_founding_a_clan(run):
    founder = UserFactory(trust_level=1)
    assert _access(run(create_clan, founder, name="New Dawn", tag="ND")) == _closed(founder)


def test_deleting_an_account(run):
    member = add_user(make_clan())
    channel = user_channel(member.pk)
    assert (channel, "access_changed", {}) in run(member.delete)


def test_nothing_goes_out_when_the_change_is_rolled_back(run):
    def roll_back():
        with transaction.atomic():
            publish("rt:user:1", "x", {})
            transaction.set_rollback(True)

    assert run(roll_back) == []


def test_a_broken_valkey_or_payload_never_raises(run, monkeypatch, caplog):
    assert run(publish, "rt:user:1", "x", {"bad": object()}) == []
    monkeypatch.setattr(shard_store, "get_client", lambda: object())
    assert run(publish, "rt:user:1", "x", {}) == []
    assert "Could not publish x" in caplog.text
    assert "Could not publish to 1 channel(s)" in caplog.text


def _created(events):
    return [(channel, data) for channel, type, data in events if type == "notification.created"]


def test_a_notification_is_announced_with_its_id_and_kind_only(run):
    users = UserFactory.create_batch(2)
    events = run(notify, [u.pk for u in users], "clan_kicked", data={"secret": 1})
    assert sorted(_created(events)) == sorted(
        (user_channel(n.recipient_id), {"id": n.pk, "kind": "clan_kicked"})
        for n in Notification.objects.all()
    )
    assert len(events) == 2


def test_a_dropped_duplicate_is_not_announced(run):
    first, second = UserFactory.create_batch(2)
    assert len(_created(run(notify, [first.pk], "follow", dedupe_key="k"))) == 1
    assert run(notify, [first.pk], "follow", dedupe_key="k") == []
    # Only the person who didn't have it yet.
    events = _created(run(notify, [first.pk, second.pk], "follow", dedupe_key="k"))
    new = Notification.objects.get(recipient=second)
    assert events == [(user_channel(second.pk), {"id": new.pk, "kind": "follow"})]


def test_a_replaced_notification_is_announced_when_it_turns_unread_again(run):
    user = UserFactory()
    args = {"dedupe_key": "k", "replace": True}
    run(notify, [user.pk], "follow", **args)
    row = Notification.objects.get()
    Notification.objects.update(read_at=timezone.now())
    assert run(notify, [user.pk], "follow", **args) == []
    Notification.objects.update(created_at=timezone.now() - timedelta(days=2))
    assert _created(run(notify, [user.pk], "follow", **args)) == [
        (user_channel(user.pk), {"id": row.pk, "kind": "follow"})
    ]
    row.refresh_from_db()
    assert row.read_at is None


def test_only_a_save_that_deactivates_closes_streams(run):
    user = UserFactory()
    assert run(user.save) == []
    user.is_active = False
    assert run(user.save, update_fields=["display_name"]) == []
    assert run(user.save, update_fields=["is_active"]) == _closed(user)
