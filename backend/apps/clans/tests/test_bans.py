import pytest

from apps.clans.models import Clan, ClanApplication, ClanBan, ClanEvent
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(slug="alpha")


@pytest.fixture
def leader(clan):
    return Api(leader_of(clan))


def test_banning_a_member_removes_them(clan, leader):
    user = add_user(clan, username="Naruto")
    res = leader.post("alpha/bans", {"username": "naruto", "reason": " Spam <b>& more</b> "})
    assert res.status_code == 201
    data = res.json()
    assert data["user"]["username"] == "Naruto"
    assert (data["reason"], data["banned_by"]) == ("Spam & more", leader_of(clan).username)
    clan.refresh_from_db()
    assert clan.member_count == clan.memberships.count() == 1
    event = ClanEvent.objects.get()
    assert (event.kind, event.target, event.details) == ("banned", user, {"was_member": True})


@pytest.mark.parametrize("policy", ["open", "approval"])
def test_banned_users_stay_out_until_unbanned(clan, leader, policy):
    Clan.objects.filter(pk=clan.pk).update(join_policy=policy)
    user = UserFactory()
    application = ClanApplication.objects.create(clan=clan, user=user)
    elsewhere = ClanApplication.objects.create(clan=make_clan(), user=user)

    assert leader.post("alpha/bans", {"username": user.username}).status_code == 201
    application.refresh_from_db()
    elsewhere.refresh_from_db()
    assert (application.status, elsewhere.status) == ("cancelled", "pending")
    assert error(Api(user).post("alpha/join")) == (403, "banned_from_clan")

    assert leader.delete(f"alpha/bans/{user.username.upper()}").status_code == 204
    kinds = ClanEvent.objects.order_by("id").values_list("kind", flat=True)
    assert list(kinds) == ["banned", "unbanned"]
    assert Api(user).post("alpha/join").status_code == (200 if policy == "open" else 201)


@pytest.mark.parametrize(
    ("actor", "target", "allowed"),
    [
        ("leader", "co_leader", True),
        ("co_leader", "leader", False),
        ("co_leader", "co_leader", False),
        ("co_leader", "officer", True),
        ("officer", "co_leader", False),
        ("officer", "officer", False),
        ("officer", "member", True),
        ("member", "member", False),
        ("member", None, False),
        ("officer", None, True),
    ],
)
def test_who_may_ban_whom(clan, actor, target, allowed):
    def person(role):
        if role is None:
            return UserFactory()
        return leader_of(clan) if role == "leader" else add_user(clan, role)

    victim = person(target)
    res = Api(person(actor)).post("alpha/bans", {"username": victim.username})
    if allowed:
        assert res.status_code == 201
    else:
        assert error(res) == (403, "insufficient_role")
    assert ClanBan.objects.exists() == allowed


def test_refusals(clan, leader):
    user = UserFactory()
    body = {"username": user.username}
    leader.post("alpha/bans", body)
    assert error(leader.post("alpha/bans", body)) == (409, "already_banned")
    own = {"username": leader_of(clan).username}
    assert error(leader.post("alpha/bans", own)) == (400, "cannot_target_self")
    assert error(leader.post("alpha/bans", {"username": "ghost"})) == (404, "member_not_found")
    assert error(leader.delete("alpha/bans/ghost")) == (404, "member_not_found")
    long = {"username": UserFactory().username, "reason": "x" * 201}
    assert error(leader.post("alpha/bans", long)) == (422, "validation_error")
    assert error(leader.post("nope/bans", body)) == (404, "clan_not_found")
    for outsider, expected in (
        (None, (401, "not_authenticated")),
        (UserFactory(), (403, "not_a_member")),
    ):
        assert error(Api(outsider).post("alpha/bans", body)) == expected
        assert error(Api(outsider).get("alpha/bans")) == expected
        assert error(Api(outsider).delete(f"alpha/bans/{user.username}")) == expected
    assert error(Api(add_user(clan)).get("alpha/bans")) == (403, "insufficient_role")


def test_list_is_newest_first_with_constant_queries(clan, leader, django_assert_num_queries):
    names = [UserFactory().username for _ in range(3)]
    for name in names:
        leader.post("alpha/bans", {"username": name})
    with django_assert_num_queries(5):  # session, user, clan, membership, bans
        bans = leader.get("alpha/bans").json()
    assert [ban["user"]["username"] for ban in bans] == names[::-1]
    leader_of(clan).delete()
    assert ClanBan.objects.first().banned_by is None
