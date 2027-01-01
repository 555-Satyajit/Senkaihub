"""What happens to a clan when somebody's account is deleted."""

import pytest
from django.urls import reverse

from apps.clans.models import Clan, ClanApplication, ClanBan, ClanEvent, ClanMembership
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.users.models import User
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


@pytest.fixture
def admin(client):
    client.force_login(UserFactory(is_staff=True, is_superuser=True))
    return client


@pytest.mark.parametrize("status", ["active", "suspended"])
def test_member_count_follows(clan, status):
    member = add_user(clan)
    Clan.objects.filter(pk=clan.pk).update(status=status)
    member.delete()
    clan.refresh_from_db()
    assert (clan.status, clan.member_count, clan.memberships.count()) == (status, 1, 1)
    event = ClanEvent.objects.get()
    assert (event.kind, event.details) == ("left", {"reason": "account_deleted"})


def test_deleting_several_users_at_once(clan):
    ids = [add_user(clan).pk, leader_of(clan).pk]
    add_user(clan)
    User.objects.filter(pk__in=ids).delete()
    clan.refresh_from_db()
    assert (clan.status, clan.member_count, clan.memberships.count()) == ("active", 1, 1)


def test_the_last_one_there_closes_the_clan(clan):
    leader_of(clan).delete()
    clan.refresh_from_db()
    assert (clan.status, clan.member_count) == ("disbanded", 0)


def test_admin_can_delete_a_user_with_clan_rows(clan, admin):
    member = add_user(clan)
    other = make_clan()
    ClanApplication.objects.create(clan=other, user=member, status="rejected")
    ClanBan.objects.create(clan=other, user=member)
    url = reverse("admin:users_user_delete", args=[member.pk])
    assert admin.post(url, {"post": "yes"}).status_code == 302
    assert not User.objects.filter(pk=member.pk).exists()
    clan.refresh_from_db()
    assert clan.member_count == 1


@pytest.mark.parametrize("model", [ClanMembership, ClanApplication, ClanBan])
def test_admin_cannot_delete_the_rows_on_their_own(clan, admin, model):
    if model is ClanMembership:
        row = clan.memberships.get()
    else:
        row = model.objects.create(clan=clan, user=UserFactory())
    name = f"admin:clans_{model._meta.model_name}"
    delete_url = reverse(f"{name}_delete", args=[row.pk])

    page = admin.get(reverse(f"{name}_change", args=[row.pk]))
    assert page.status_code == 200
    assert delete_url not in page.content.decode()
    assert admin.post(delete_url, {"post": "yes"}).status_code == 403
    admin.post(
        reverse(f"{name}_changelist"),
        {"action": "delete_selected", "_selected_action": [row.pk], "post": "yes"},
    )
    assert model.objects.filter(pk=row.pk).exists()
