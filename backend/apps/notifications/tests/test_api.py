from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.clans.models import Clan
from apps.clans.tests.factories import add_user, make_clan
from apps.flags.models import FeatureFlag
from apps.notifications.models import Notification
from apps.notifications.services import purge_old_notifications
from apps.posts.models import Post
from apps.posts.tests.factories import PostFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
Kind = Notification.Kind
URL = "/api/notifications/"


def _client(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


def _make(user, kind=Kind.FOLLOW, **fields) -> Notification:
    return Notification.objects.create(recipient=user, kind=kind, **fields)


def _items(user, **params):
    return _client(user).get(URL, params).json()["items"]


def _count(user) -> int:
    return _client(user).get(f"{URL}unread-count").json()["count"]


def _read(user, body):
    return _client(user).post(f"{URL}read", body, content_type="application/json")


def test_signed_out_is_401():
    client = Client()
    assert client.get(URL).status_code == 401
    assert client.get(f"{URL}unread-count").status_code == 401
    response = client.post(f"{URL}read", {"all": True}, content_type="application/json")
    assert response.status_code == 401


def test_flag_off():
    FeatureFlag.objects.update_or_create(key="notifications", defaults={"is_enabled": False})
    assert _client(UserFactory()).get(URL).json()["code"] == "FEATURE_DISABLED"


def test_others_notifications_cant_be_read_or_marked():
    owner, other = UserFactory(), UserFactory()
    notification = _make(owner)
    assert _items(other) == []
    assert _read(other, {"ids": [notification.pk]}).status_code == 200
    assert _read(other, {"all": True}).status_code == 200
    assert _count(owner) == 1


def test_marking_some_then_all():
    user = UserFactory()
    first, _, _ = (_make(user) for _ in range(3))
    assert _read(user, {"ids": [first.pk]}).json() == {"count": 2}
    assert len(_items(user, unread=True)) == 2
    assert _read(user, {"all": True}).json() == {"count": 0}
    assert len(_items(user)) == 3


@pytest.mark.parametrize("body", [{}, {"all": False}, {"ids": [1], "all": True}])
def test_read_needs_ids_or_all(body):
    assert _read(UserFactory(), body).status_code == 422


def test_pages_dont_repeat_or_skip():
    user = UserFactory()
    made = [_make(user).pk for _ in range(25)]
    Notification.objects.update(created_at=timezone.now())  # ties are broken by id
    client = _client(user)
    first = client.get(URL).json()
    second = client.get(URL, {"cursor": first["next_cursor"]}).json()
    assert [item["id"] for item in first["items"] + second["items"]] == made[::-1]
    assert second["next_cursor"] is None
    assert client.get(URL, {"cursor": "nonsense"}).status_code == 400


def test_post_no_longer_visible_is_hidden_and_not_counted():
    clan = make_clan()
    member = add_user(clan)
    post = PostFactory(clan=clan, audience=Post.Audience.CLAN)
    _make(member, Kind.REPLY, post=post)
    assert len(_items(member)) == _count(member) == 1
    member.clan_memberships.all().delete()
    assert len(_items(member)) == _count(member) == 0


def test_clans_filter():
    user = UserFactory()
    _make(user)
    _make(user, Kind.CLAN_KICKED, clan=make_clan())
    assert [item["kind"] for item in _items(user, clans=True)] == ["clan_kicked"]


def test_clan_shown_only_as_far_as_its_page_is():
    clan = make_clan()
    member, outsider = add_user(clan), UserFactory()
    for user in (member, outsider):
        _make(user, Kind.CLAN_REJECTED, clan=clan)
    assert _items(outsider)[0]["clan"]["slug"] == clan.slug
    Clan.objects.filter(pk=clan.pk).update(status=Clan.Status.SUSPENDED)
    assert _items(outsider)[0]["clan"] is None
    assert _items(member)[0]["clan"]["slug"] == clan.slug
    Clan.objects.filter(pk=clan.pk).update(status=Clan.Status.DISBANDED)
    assert _items(outsider)[0]["clan"]["slug"] is None
    assert _items(outsider)[0]["clan"]["name"] == clan.name


def test_new_leader_is_told_so():
    user, other = UserFactory(), UserFactory()
    for recipient in (user, other):
        _make(recipient, Kind.CLAN_LEADER_CHANGED, data={"leader_id": user.pk})
    assert _items(user)[0]["is_new_leader"] is True
    assert _items(other)[0]["is_new_leader"] is False


def test_list_takes_a_fixed_number_of_queries(django_assert_max_num_queries):
    user = UserFactory()
    for _ in range(5):
        _make(user, Kind.COMMENT, post=PostFactory(), actor=UserFactory())
    client = _client(user)
    client.get(URL)
    with django_assert_max_num_queries(6):
        assert len(client.get(URL).json()["items"]) == 5


def test_purge_keeps_recent_ones():
    user = UserFactory()
    old, recent = _make(user), _make(user)
    Notification.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=91))
    assert purge_old_notifications() == 1
    assert list(Notification.objects.all()) == [recent]
