"""What admins can do to a clan, and what a suspension leaves its members."""

import uuid

import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Permission
from django.urls import reverse

from apps.clans.models import Clan, ClanApplication, ClanEvent, ClanRole
from apps.clans.safety_services import clear_images, reset_name, suspend_clan, unsuspend_clan
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.posts.tests.factories import PostCategoryFactory, PostFactory
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(slug="alpha", name="Bad Name", join_policy="open")


@pytest.fixture
def staff():
    return UserFactory(is_staff=True, is_superuser=True)


def kinds(clan) -> list[str]:
    return list(clan.events.order_by("pk").values_list("kind", flat=True))


def test_suspended_clan_is_hidden_from_outsiders_only(clan, staff):
    member, outsider = add_user(clan), UserFactory()
    assert suspend_clan(clan.pk, by=staff)
    assert error(Api(outsider).get("alpha")) == (404, "clan_not_found")
    assert Api(outsider).get().json()["items"] == []
    seen = Api(member).get("alpha").json()
    assert (seen["is_suspended"], seen["viewer"]["permissions"]) == (True, [])
    assert unsuspend_clan(clan.pk, by=staff)
    assert Api(outsider).get("alpha").json()["is_suspended"] is False
    assert kinds(clan) == ["suspended", "unsuspended"]


def test_suspending_twice_records_one_event(clan, staff):
    assert suspend_clan(clan.pk, by=staff)
    assert not suspend_clan(clan.pk, by=staff)
    assert kinds(clan) == ["suspended"]


def test_every_write_but_leaving_is_refused(clan, staff):
    leader, member = leader_of(clan), add_user(clan)
    application = ClanApplication.objects.create(clan=clan, user=UserFactory())
    post = PostFactory(author=member, clan=clan)
    api = Api(leader)
    link = api.post("alpha/invites", {"expires_in_days": 7, "max_uses": 5}).json()
    suspend_clan(clan.pk, by=staff)
    new_post = {
        "title": "Hi",
        "caption": "Text",
        "category_slug": PostCategoryFactory().slug,
        "clan_slug": "alpha",
    }
    person = f"alpha/members/{member.username}"
    writes = [
        api.patch("alpha", {"motto": "New"}),
        api.post("alpha/join"),
        api.post(f"alpha/applications/{application.pk}/accept"),
        api.post(f"alpha/applications/{application.pk}/reject"),
        api.patch(person, {"role": "officer"}),
        api.delete(person),
        api.post("alpha/bans", {"username": member.username}),
        api.delete(f"alpha/bans/{member.username}"),
        api.post("alpha/transfer", {"username": member.username}),
        api.delete("alpha", {"confirm_name": clan.name}),
        api.put(f"alpha/posts/{post.public_id}/pin"),
        api.delete(f"alpha/posts/{post.public_id}/pin"),
        api.delete(f"alpha/posts/{post.public_id}"),
        api.post("alpha/invites", {"username": UserFactory().username}),
        api.delete(f"alpha/invites/{link['id']}"),
        api.post(f"invites/{link['code']}/accept"),
        api.client.post(
            "/api/posts/",
            new_post,
            content_type="application/json",
            headers={"Idempotency-Key": str(uuid.uuid4())},
        ),
        api.post("alpha/leave"),
    ]
    assert [error(response) for response in writes] == [(403, "clan_suspended")] * len(writes)


def test_members_can_leave_a_suspended_clan_and_join_another(clan, staff):
    other = make_clan(slug="beta", join_policy="open")
    member = Api(add_user(clan, ClanRole.CO_LEADER))
    suspend_clan(clan.pk, by=staff)
    assert member.post("alpha/leave").status_code == 204
    assert member.post("beta/join").status_code == 200
    clan.refresh_from_db()
    assert (clan.status, clan.member_count, other.memberships.count()) == ("suspended", 1, 2)


def test_a_leader_who_is_alone_cant_leave_it_either(clan, staff):
    suspend_clan(clan.pk, by=staff)
    assert error(Api(leader_of(clan)).post("alpha/leave")) == (403, "clan_suspended")


def test_reset_name(clan, staff):
    Clan.objects.filter(pk=make_clan().pk).update(name=f"clan {clan.pk}")  # somebody took it
    assert reset_name(clan.pk, by=staff) == f"Clan {clan.pk}-2"
    clan.refresh_from_db()
    assert (clan.name, clan.slug) == (f"Clan {clan.pk}-2", "alpha")
    assert "Bad Name" not in str(list(clan.events.values()))


def test_clear_images(clan, staff):
    assert not clear_images(clan.pk, by=staff)
    Clan.objects.update(crest_url="https://cdn.test/a.webp", banner_url="https://cdn.test/b.webp")
    assert clear_images(clan.pk, by=staff)
    clan.refresh_from_db()
    assert (clan.crest_url, clan.banner_url) == ("", "")
    assert kinds(clan) == ["images_cleared"]


def test_disbanded_clans_are_left_alone(clan, staff):
    Clan.objects.update(status="disbanded")
    with pytest.raises(RuleViolation, match="not found"):
        suspend_clan(clan.pk, by=staff)


def _run_action(client, user, clan, action):
    client.force_login(user)
    data = {"action": action, "_selected_action": [clan.pk]}
    return client.post(reverse("admin:clans_clan_changelist"), data)


@pytest.mark.parametrize(
    ("action", "kind"), [("suspend", "suspended"), ("reset_name", "name_reset")]
)
def test_admin_actions(client, staff, clan, action, kind):
    assert _run_action(client, staff, clan, action).status_code == 302
    event = ClanEvent.objects.get()
    assert (event.kind, event.actor) == (kind, staff)
    assert LogEntry.objects.filter(user=staff, object_id=str(clan.pk)).count() == 1


def test_admin_actions_need_the_change_permission(client, clan):
    viewer = UserFactory(is_staff=True)
    viewer.user_permissions.add(Permission.objects.get(codename="view_clan"))
    _run_action(client, viewer, clan, "suspend")
    clan.refresh_from_db()
    assert clan.status == "active"
