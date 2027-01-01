import pytest
from django.contrib.auth.models import AnonymousUser
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.clans.events import record_event
from apps.clans.models import ClanApplication, ClanBan, ClanEvent, ClanRole
from apps.clans.selectors import membership_of
from apps.clans.tests.factories import ClanFactory, ClanMembershipFactory
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _refused(create) -> bool:
    try:
        with transaction.atomic():
            create()
    except IntegrityError:
        return True
    return False


def test_one_clan_per_user():
    membership = ClanMembershipFactory()
    assert _refused(lambda: ClanMembershipFactory(user=membership.user))


def test_one_leader_per_clan():
    leader = ClanMembershipFactory(role=ClanRole.LEADER)
    assert _refused(lambda: ClanMembershipFactory(clan=leader.clan, role=ClanRole.LEADER))
    ClanMembershipFactory(clan=leader.clan, role=ClanRole.CO_LEADER)
    ClanMembershipFactory(clan=leader.clan, role=ClanRole.CO_LEADER)
    ClanMembershipFactory(role=ClanRole.LEADER)  # another clan has its own


@pytest.mark.parametrize(
    "duplicate", [{"name": "BLUE LOCK"}, {"slug": "blue-lock"}, {"tag": "blu"}, {"tag": "BLU"}]
)
def test_names_are_unique_until_released(duplicate):
    clan = ClanFactory(name="Blue Lock", slug="blue-lock", tag="BLU")
    assert _refused(lambda: ClanFactory(**duplicate))

    clan.names_released_at = timezone.now()
    clan.save()
    ClanFactory(**duplicate)


def test_one_pending_application_per_clan_and_user():
    clan, user = ClanFactory(), UserFactory()
    first = ClanApplication.objects.create(clan=clan, user=user)
    assert _refused(lambda: ClanApplication.objects.create(clan=clan, user=user))

    first.status = ClanApplication.Status.REJECTED
    first.save()
    ClanApplication.objects.create(clan=clan, user=user)


def test_one_ban_per_clan_and_user():
    clan, user = ClanFactory(), UserFactory()
    ClanBan.objects.create(clan=clan, user=user)
    assert _refused(lambda: ClanBan.objects.create(clan=clan, user=user))


def test_membership_of(django_assert_num_queries):
    membership = ClanMembershipFactory()
    with django_assert_num_queries(1):
        found = membership_of(membership.user)
        assert found.clan.name == membership.clan.name
    assert membership_of(UserFactory()) is None
    assert membership_of(AnonymousUser()) is None
    assert membership_of(None) is None


def test_record_event():
    clan, actor, target = ClanFactory(), UserFactory(), UserFactory()
    record_event(
        clan, ClanEvent.Kind.ROLE_CHANGED, actor=actor, target=target, details={"to": "officer"}
    )
    record_event(clan, ClanEvent.Kind.CREATED)
    changed, created = ClanEvent.objects.order_by("pk")
    assert (changed.actor, changed.target, changed.details) == (actor, target, {"to": "officer"})
    assert (created.actor, created.target, created.details) == (None, None, {})


@pytest.mark.parametrize(
    "model", ["clan", "clanmembership", "clanapplication", "clanban", "clanevent"]
)
def test_admin_is_read_only(admin_client, model):
    membership = ClanMembershipFactory(role=ClanRole.LEADER)
    record_event(membership.clan, ClanEvent.Kind.CREATED, actor=membership.user)
    username = membership.user.username
    assert admin_client.get(f"/admin/clans/{model}/", {"q": username}).status_code == 200
    assert admin_client.get(f"/admin/clans/{model}/add/").status_code == 403
