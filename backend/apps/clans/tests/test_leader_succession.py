"""Who takes over when a clan's leader is gone."""

from datetime import timedelta
from unittest import mock

import pytest
from django.utils import timezone

from apps.clans import succession_services
from apps.clans.models import Clan, ClanEvent, ClanMembership, ClanRole
from apps.clans.succession_services import replace_inactive_leaders
from apps.clans.tests.factories import ClanFactory, add_user, leader_of, make_clan
from apps.notifications.models import Notification
from apps.users.models import User
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def ago(days: int):
    return timezone.now() - timedelta(days=days)


def member(clan, role=ClanRole.MEMBER, *, seen=0, joined=0, **fields) -> User:
    user = add_user(clan, role, last_active_at=ago(seen), **fields)
    ClanMembership.objects.filter(user=user).update(joined_at=ago(joined))
    return user


@pytest.fixture
def clan():
    """A clan whose leader hasn't been here for 31 days."""
    return make_clan(UserFactory(last_active_at=ago(31)))


def test_highest_role_first_then_longest_serving(clan):
    old_leader = leader_of(clan)
    member(clan, joined=300)
    member(clan, ClanRole.OFFICER, joined=200)
    member(clan, ClanRole.CO_LEADER, joined=250, seen=40)  # inactive too
    member(clan, ClanRole.CO_LEADER, joined=10)
    expected = member(clan, ClanRole.CO_LEADER, joined=20)
    assert replace_inactive_leaders() == 1
    assert leader_of(clan) == expected
    assert clan.memberships.get(user=old_leader).role == ClanRole.MEMBER
    event = ClanEvent.objects.get()
    assert (event.kind, event.actor, event.target) == ("leader_changed", None, expected)
    assert event.details["reason"] == "inactive"


def test_running_it_twice_changes_nothing_more(clan):
    successor = member(clan)
    member(clan)
    assert replace_inactive_leaders() == 1
    before = list(clan.memberships.order_by("pk").values())
    assert replace_inactive_leaders() == 0
    assert list(clan.memberships.order_by("pk").values()) == before
    assert leader_of(clan) == successor
    assert ClanEvent.objects.count() == 1


def test_everyone_is_told(clan, django_capture_on_commit_callbacks):
    member(clan)
    with django_capture_on_commit_callbacks(execute=True):
        replace_inactive_leaders()
    assert Notification.objects.filter(kind="clan_leader_changed").count() == 2


def test_active_leaders_stay():
    clan = make_clan(UserFactory(last_active_at=ago(29)))
    leader = leader_of(clan)
    member(clan, ClanRole.CO_LEADER)
    assert replace_inactive_leaders() == 0
    assert leader_of(clan) == leader


def test_someone_never_seen_counts_from_sign_up():
    new = make_clan(UserFactory(last_active_at=None))
    old = make_clan(UserFactory(last_active_at=None, date_joined=ago(60)))
    member(new)
    successor = member(old)
    assert replace_inactive_leaders() == 1
    assert leader_of(old) == successor


def test_deactivated_leader_is_replaced_however_recent():
    clan = make_clan(UserFactory(last_active_at=ago(0), is_active=False))
    successor = member(clan)
    member(clan, ClanRole.OFFICER, is_active=False)
    assert replace_inactive_leaders() == 1
    assert leader_of(clan) == successor


def test_deleted_leader_is_replaced_and_the_count_is_right(clan):
    successor = member(clan, ClanRole.OFFICER)
    member(clan)
    leader_of(clan).delete()
    assert replace_inactive_leaders() == 1
    clan.refresh_from_db()
    assert leader_of(clan) == successor
    assert clan.member_count == clan.memberships.count() == 2


def test_nobody_active_changes_nothing(clan):
    leader = leader_of(clan)
    member(clan, seen=90)
    assert replace_inactive_leaders() == 0
    assert leader_of(clan) == leader
    assert not ClanEvent.objects.exists()


def test_empty_clan_is_disbanded():
    clan = ClanFactory()
    replace_inactive_leaders()
    clan.refresh_from_db()
    assert clan.status == Clan.Status.DISBANDED


def test_suspended_clans_are_left_alone(clan):
    member(clan)
    Clan.objects.update(status=Clan.Status.SUSPENDED)
    assert replace_inactive_leaders() == 0


def test_one_failing_clan_doesnt_stop_the_others(clan, caplog):
    member(clan)
    other = make_clan(UserFactory(last_active_at=ago(31)))
    successor = member(other)
    replace = succession_services._replace_leader

    def failing(clan_id, cutoff):
        if clan_id == clan.pk:
            raise RuntimeError
        return replace(clan_id, cutoff)

    with mock.patch.object(succession_services, "_replace_leader", failing):
        assert replace_inactive_leaders() == 1
    assert leader_of(other) == successor
    assert f"Could not replace the leader of clan {clan.pk}" in caplog.text
