"""Pause, quiet hours, hidden details and group choices, checked just before a popup is sent."""

import json
from datetime import UTC, datetime, time, timedelta
from unittest import mock

import pytest
from django.utils import timezone

from apps.clans.tests.factories import add_user, make_clan
from apps.notifications import push_delivery, services, tasks
from apps.notifications.groups import BELL_ONLY
from apps.notifications.models import (
    Notification,
    PopupSettings,
    PushSubscription,
)
from apps.notifications.popup_settings import are_popups_held_back
from apps.posts.models import Post
from apps.posts.tests.factories import PostFactory
from apps.users.tests.factories import UserFactory

from .test_settings import URL, _client, _patch

pytestmark = pytest.mark.django_db
Kind = Notification.Kind
NIGHT = {"is_on": True, "start": "23:00", "end": "07:00", "time_zone": "Europe/Paris"}


@pytest.fixture(autouse=True)
def sent(monkeypatch, settings):
    """The payloads that reached the push service, as text."""
    settings.VAPID_PUBLIC_KEY = settings.VAPID_PRIVATE_KEY = "key"
    settings.VAPID_SUBJECT = "mailto:push@example.com"
    payloads = []
    monkeypatch.setattr(
        push_delivery, "webpush", lambda info, data, **options: payloads.append(data)
    )
    return payloads


@pytest.fixture
def notify(django_capture_on_commit_callbacks):
    def call(*args, **kwargs):
        with django_capture_on_commit_callbacks(execute=True):
            services.notify(*args, **kwargs)

    return call


def _user_with_device():
    user = UserFactory()
    device = PushSubscription.objects.create(
        user=user,
        endpoint=f"https://push.test/{user.pk}",
        session_expires_at=timezone.now() + timedelta(days=14),
    )
    return user, device


def _saved(user) -> dict:
    return _client(user).get(URL).json()


def _at(moment: datetime):
    return mock.patch("django.utils.timezone.now", return_value=moment)


def test_defaults():
    settings = _saved(UserFactory())
    assert settings["pause"] == {"is_paused": False, "until": None}
    assert settings["quiet_hours"] == {
        "is_on": False,
        "start": "23:00",
        "end": "07:00",
        "time_zone": "UTC",
    }
    assert settings["hide_details"] is False
    assert not PopupSettings.objects.exists()


def test_changing_one_keeps_the_others():
    user, other = UserFactory(), UserFactory()
    _patch(user, {"quiet_hours": NIGHT})
    _patch(user, {"hide_details": True})
    response = _patch(user, {"pause": "until_on"})
    assert response.json() == _saved(user)
    settings = _saved(user)
    assert settings["quiet_hours"] == NIGHT
    assert settings["hide_details"] is True
    assert settings["pause"] == {"is_paused": True, "until": None}
    assert _saved(other)["hide_details"] is False


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"end": "23:00"}, 400),
        ({"time_zone": "Mars/Olympus"}, 400),
        ({"time_zone": "../etc/passwd"}, 400),
        ({"start": "24:00"}, 422),
        ({"start": "9:00"}, 422),
    ],
)
def test_one_invalid_setting_changes_nothing(change, status):
    user = UserFactory()
    before = _saved(user)
    body = {"groups": {"comments": "off"}, "pause": "1h", "quiet_hours": {**NIGHT, **change}}
    assert _patch(user, body).status_code == status
    assert _saved(user) == before


def test_an_invalid_group_keeps_the_popup_settings():
    user = UserFactory()
    body = {"groups": {"clan_changes": "off"}, "hide_details": True}
    assert _patch(user, body).status_code == 400
    assert _saved(user)["hide_details"] is False


@pytest.mark.parametrize("name", ["Asia/Kolkata", "Asia/Calcutta", "America/New_York", "UTC"])
def test_names_that_browsers_send_are_known(name):
    assert _patch(UserFactory(), {"quiet_hours": {**NIGHT, "time_zone": name}}).status_code == 200


@pytest.mark.parametrize(("pause", "hours"), [("1h", 1), ("8h", 8)])
def test_a_timed_pause_ends_by_itself(pause, hours):
    user = UserFactory()
    start = datetime(2027, 1, 2, 12, tzinfo=UTC)
    with _at(start):
        _patch(user, {"pause": pause})
    popups = PopupSettings.objects.get()
    end = start + timedelta(hours=hours)
    assert popups.paused_until == end
    assert are_popups_held_back(popups, end - timedelta(seconds=1))
    assert not are_popups_held_back(popups, end)
    with _at(end):
        assert _saved(user)["pause"] == {"is_paused": False, "until": None}


def test_turning_a_pause_off():
    user = UserFactory()
    _patch(user, {"pause": "8h"})
    _patch(user, {"pause": "off"})
    assert _saved(user)["pause"] == {"is_paused": False, "until": None}


@pytest.mark.parametrize(
    ("zone", "start", "end", "moment", "is_quiet"),
    [
        # Within one day; the start is quiet, the end isn't.
        ("UTC", 13, 15, "2027-01-02T12:59", False),
        ("UTC", 13, 15, "2027-01-02T13:00", True),
        ("UTC", 13, 15, "2027-01-02T14:59", True),
        ("UTC", 13, 15, "2027-01-02T15:00", False),
        # Past midnight.
        ("UTC", 23, 7, "2027-01-02T22:59", False),
        ("UTC", 23, 7, "2027-01-02T23:00", True),
        ("UTC", 23, 7, "2027-01-03T06:59", True),
        ("UTC", 23, 7, "2027-01-03T07:00", False),
        # Kolkata is 5:30 ahead.
        ("Asia/Kolkata", 23, 7, "2027-01-02T17:29", False),
        ("Asia/Kolkata", 23, 7, "2027-01-02T17:30", True),
        ("Asia/Kolkata", 23, 7, "2027-01-03T01:30", False),
        # New York is 5 hours behind until the night of 14 March, then 4.
        ("America/New_York", 23, 7, "2027-03-13T11:59", True),
        ("America/New_York", 23, 7, "2027-03-13T12:00", False),
        ("America/New_York", 23, 7, "2027-03-14T10:59", True),
        ("America/New_York", 23, 7, "2027-03-14T11:00", False),
        # And 5 again from the night of 7 November.
        ("America/New_York", 23, 7, "2027-11-07T02:59", False),
        ("America/New_York", 23, 7, "2027-11-07T03:00", True),
        ("America/New_York", 23, 7, "2027-11-07T11:59", True),
        ("America/New_York", 23, 7, "2027-11-07T12:00", False),
    ],
)
def test_quiet_hours(zone, start, end, moment, is_quiet):
    popups = PopupSettings(
        has_quiet_hours=True, quiet_start=time(start), quiet_end=time(end), time_zone=zone
    )
    now = datetime.fromisoformat(moment).replace(tzinfo=UTC)
    assert are_popups_held_back(popups, now) is is_quiet
    popups.has_quiet_hours = False
    assert not are_popups_held_back(popups, now)


def _all_day() -> dict:
    """Quiet hours around this moment."""
    now = timezone.now()
    start, end = now - timedelta(hours=2), now + timedelta(hours=2)
    return {"is_on": True, "start": f"{start:%H:%M}", "end": f"{end:%H:%M}", "time_zone": "UTC"}


@pytest.mark.parametrize("held_by", ["bell only", "pause", "quiet hours"])
def test_held_back_stays_in_the_bell_and_is_never_sent(notify, sent, held_by):
    user, device = _user_with_device()
    hold, release = {
        "bell only": ({"groups": {"comments": "bell"}}, {"groups": {"comments": "popup"}}),
        "pause": ({"pause": "1h"}, {"pause": "off"}),
        "quiet hours": (
            {"quiet_hours": _all_day()},
            {"quiet_hours": {**_all_day(), "is_on": False}},
        ),
    }[held_by]
    assert _patch(user, hold).status_code == 200
    with mock.patch.object(tasks.send_push_task, "retry") as retry:
        notify([user.pk], Kind.COMMENT)
    assert Notification.objects.filter(recipient=user, read_at=None).exists()
    assert sent == []
    assert not retry.called

    _patch(user, release)
    assert sent == []
    notify([user.pk], Kind.COMMENT)
    assert len(sent) == 1


def test_followers_are_bell_only_until_chosen(notify, sent):
    user, _ = _user_with_device()
    notify([user.pk], Kind.FOLLOW)
    assert sent == []
    _patch(user, {"groups": {"followers": "popup"}})
    notify([user.pk], Kind.FOLLOW)
    assert len(sent) == 1


def test_only_devices_of_people_who_want_a_popup_get_a_task(django_assert_num_queries):
    (popup, popup_device), (bell, _), (default, _) = (_user_with_device() for _ in range(3))
    _patch(popup, {"groups": {"followers": "popup"}})
    _patch(bell, {"groups": {"followers": "bell", "comments": "bell"}})
    rows = [
        Notification.objects.create(recipient=user, kind=Kind.FOLLOW)
        for user in (popup, bell, default)
    ]
    with django_assert_num_queries(2):
        found = push_delivery.devices_to_notify([row.pk for row in rows])
    assert found == [(rows[0].pk, popup_device.pk)]


@pytest.mark.parametrize(
    "change", [{"pause": "until_on"}, {"groups": {"comments": "off"}}, {"quiet_hours": None}]
)
def test_a_change_between_two_tries_counts(sent, monkeypatch, change):
    user, device = _user_with_device()
    notification = Notification.objects.create(recipient=user, kind=Kind.COMMENT)
    busy = mock.Mock(side_effect=push_delivery.requests.ConnectionError)
    with monkeypatch.context() as patch:
        patch.setattr(push_delivery, "webpush", busy)
        with pytest.raises(push_delivery.PushServiceBusy):
            push_delivery.send_push(notification.pk, device.pk)
    _patch(user, {"quiet_hours": _all_day()} if "quiet_hours" in change else change)
    push_delivery.send_push(notification.pk, device.pk)
    assert sent == []


@pytest.mark.parametrize("kind", BELL_ONLY)
def test_messages_from_senkaihub_never_pop_up(notify, sent, kind):
    user, _ = _user_with_device()
    notify([user.pk], kind)
    assert Notification.objects.filter(recipient=user, kind=kind).exists()
    assert sent == []


@pytest.mark.parametrize("kind", [kind for kind in Kind.values if kind not in BELL_ONLY])
def test_hidden_popups_name_nobody_and_nothing(sent, kind):
    user, device = _user_with_device()
    _patch(user, {"hide_details": True, "groups": {"followers": "popup"}})
    actor = UserFactory(username="secret_actor", display_name="Secret Actor")
    clan = make_clan(name="Secret Clan", slug="secret-clan", tag="SCRT")
    notification = Notification.objects.create(
        recipient=user,
        kind=kind,
        actor=actor,
        clan=clan,
        post=PostFactory(title="Secret title"),
        data={"role": "officer", "invite_code": "secret-code", "outcome": "win"},
    )
    push_delivery.send_push(notification.pk, device.pk)
    payload = json.loads(sent[0])
    tag = payload.pop("tag")
    assert tag == notification.post.public_id.hex
    assert payload == {
        "id": notification.pk,
        "title": "SenkaiHub",
        "body": "You have a new notification",
        "url": f"/notifications/open/{notification.pk}",
    }
    for name in ("secret", "scrt"):
        assert name not in sent[0].lower()


def test_one_notification_is_only_its_owners():
    user, other = UserFactory(), UserFactory()
    notification = Notification.objects.create(
        recipient=user, kind=Kind.FOLLOW, actor=UserFactory(username="aki")
    )
    url = f"/api/notifications/{notification.pk}"
    assert _client(user).get(url).json()["actor"]["username"] == "aki"
    assert _client(other).get(url).status_code == 404
    assert _client(user).get("/api/notifications/999999").status_code == 404


def test_one_about_a_post_that_is_no_longer_visible_is_404():
    clan = make_clan()
    member = add_user(clan)
    post = PostFactory(clan=clan, audience=Post.Audience.CLAN)
    notification = Notification.objects.create(recipient=member, kind=Kind.REPLY, post=post)
    url = f"/api/notifications/{notification.pk}"
    assert _client(member).get(url).status_code == 200
    member.clan_memberships.all().delete()
    assert _client(member).get(url).status_code == 404
