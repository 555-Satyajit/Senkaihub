"""What people choose to be told about, and that `notify` follows it."""

from unittest import mock

import pytest
from django.db import DatabaseError
from django.test import Client

from apps.flags.models import FeatureFlag
from apps.notifications import preferences, services
from apps.notifications.groups import BELL_ONLY, GROUPS, Choice, Group
from apps.notifications.models import Notification, NotificationChoice
from apps.posts.services import add_comment
from apps.posts.tests.factories import PostFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
Kind = Notification.Kind
URL = "/api/notifications/settings"
DEFAULTS = {
    "comments": "popup",
    "followers": "bell",
    "clan_requests": "popup",
    "clan_changes": "popup",
    "clan_wars": "popup",
}


def _client(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


def _patch(user, body):
    return _client(user).patch(URL, body, content_type="application/json")


def _choices(user) -> dict:
    return {row["group"]: row["choice"] for row in _client(user).get(URL).json()["groups"]}


def _choose(user, group, choice):
    NotificationChoice.objects.create(user=user, group=group, choice=choice)


@pytest.fixture
def notify(django_capture_on_commit_callbacks, published):
    def call(*args, **kwargs):
        published.clear()
        with django_capture_on_commit_callbacks(execute=True):
            services.notify(*args, **kwargs)
        return published()

    return call


def test_every_kind_has_exactly_one_group():
    grouped = [kind for rule in GROUPS.values() for kind in rule.kinds]
    assert sorted([*grouped, *BELL_ONLY]) == sorted(Kind.values)
    assert set(GROUPS) == set(Group)
    assert all(rule.default in rule.choices for rule in GROUPS.values())


def test_defaults_and_allowed_choices():
    user = UserFactory()
    groups = _client(user).get(URL).json()["groups"]
    assert {row["group"]: row["choice"] for row in groups} == DEFAULTS
    allowed = {row["group"]: row["choices"] for row in groups}
    assert allowed.pop("clan_changes") == ["popup", "bell"]
    assert all(choices == ["popup", "bell", "off"] for choices in allowed.values())
    assert not NotificationChoice.objects.exists()


def test_changing_some_keeps_the_others():
    user = UserFactory()
    response = _patch(user, {"groups": {"comments": "off", "followers": "popup"}})
    assert response.status_code == 200
    assert response.json() == _client(user).get(URL).json()
    _patch(user, {"groups": {"comments": "bell"}})
    assert _choices(user) == {**DEFAULTS, "comments": "bell", "followers": "popup"}
    assert NotificationChoice.objects.count() == 2


@pytest.mark.parametrize(
    ("groups", "status"),
    [
        ({"comments": "off", "clan_changes": "off"}, 400),
        ({"comments": "off", "clan_wars": "loud"}, 422),
        ({"comments": "off", "weather": "off"}, 422),
    ],
)
def test_one_invalid_choice_changes_nothing(groups, status):
    user = UserFactory()
    assert _patch(user, {"groups": groups}).status_code == status
    assert _choices(user) == DEFAULTS


def test_settings_are_the_callers_own():
    user, other = UserFactory(), UserFactory()
    _patch(user, {"groups": {"comments": "off"}})
    assert _choices(other) == DEFAULTS
    assert Client().get(URL).status_code == 401
    assert Client().patch(URL, {}, content_type="application/json").status_code == 401


def test_flag_off():
    FeatureFlag.objects.update_or_create(key="notifications", defaults={"is_enabled": False})
    user = UserFactory()
    assert _client(user).get(URL).json()["code"] == "FEATURE_DISABLED"
    assert _patch(user, {}).json()["code"] == "FEATURE_DISABLED"


def test_off_creates_and_announces_nothing(notify):
    off, bell, default = UserFactory(), UserFactory(), UserFactory()
    _choose(off, Group.COMMENTS, Choice.OFF)
    _choose(off, Group.FOLLOWERS, Choice.POPUP)  # another group doesn't matter
    _choose(bell, Group.COMMENTS, Choice.BELL)
    events = notify([off.pk, bell.pk, default.pk], Kind.COMMENT)
    notified = set(Notification.objects.values_list("recipient_id", flat=True))
    assert notified == {bell.pk, default.pk}
    assert len(events) == 2
    assert notify([off.pk], Kind.COMMENT) == []


def test_off_keeps_old_ones_and_doesnt_make_them_unread(notify):
    user = UserFactory()
    notify([user.pk], Kind.CLAN_INVITED, dedupe_key="invite:1", data={"invite_code": "old"})
    services.mark_read(user, None)
    long_ago = Notification.objects.get().created_at - 2 * services.REPLACE_UNREAD_AFTER
    Notification.objects.update(created_at=long_ago)
    _patch(user, {"groups": {"clan_requests": "off"}})
    assert notify([user.pk], Kind.CLAN_INVITED, dedupe_key="invite:1", replace=True) == []
    kept = Notification.objects.get()
    assert kept.read_at is not None
    assert (kept.created_at, kept.data) == (long_ago, {"invite_code": "old"})


def test_important_changes_arrive_whatever_is_stored(notify):
    user = UserFactory()
    _choose(user, Group.CLAN_CHANGES, Choice.OFF)
    notify([user.pk], Kind.CLAN_KICKED)
    assert Notification.objects.filter(recipient=user).exists()


def test_choices_of_many_are_read_in_one_query(django_assert_num_queries):
    users = [UserFactory() for _ in range(5)]
    for user in users[:3]:
        _choose(user, Group.CLAN_WARS, Choice.OFF)
    with django_assert_num_queries(1):
        left = preferences.without_turned_off({user.pk for user in users}, Kind.WAR_MATCHED)
    assert left == {user.pk for user in users[3:]}


def test_comment_is_saved_when_choices_cant_be_read(django_capture_on_commit_callbacks, caplog):
    post = PostFactory()
    with (
        mock.patch.object(services, "without_turned_off", side_effect=DatabaseError),
        django_capture_on_commit_callbacks(execute=True),
    ):
        add_comment(UserFactory(), post.public_id, "Nice")
    assert post.comments.count() == 1
    assert "Could not create comment notifications" in caplog.text
