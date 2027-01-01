import pytest

from apps.clans.models import ClanApplication, ClanEvent
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import add_user, leader_of, make_clan
from apps.media.models import MediaUpload
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(name="Alpha", slug="alpha")


def _disband(user, name="Alpha"):
    return Api(user).delete("alpha", {"confirm_name": name})


def test_disband(clan):
    leader, member = leader_of(clan), add_user(clan)
    application = ClanApplication.objects.create(clan=clan, user=UserFactory())
    other = make_clan(slug="beta", join_policy="open")
    assert _disband(leader, " Alpha ").status_code == 204

    clan.refresh_from_db()
    application.refresh_from_db()
    assert (clan.status, clan.member_count, application.status) == ("disbanded", 0, "cancelled")
    event = ClanEvent.objects.get()
    assert (event.kind, event.actor) == ("disbanded", leader)
    for path in ("alpha", "alpha/members"):
        assert error(Api(member).get(path)) == (404, "clan_not_found")
    assert error(_disband(leader)) == (404, "clan_not_found")
    # Everyone is free to join another clan at once.
    for user in (leader, member):
        assert Api(user).post("beta/join").status_code == 200
    other.refresh_from_db()
    assert other.member_count == 3


@pytest.mark.parametrize("how", ["disband", "leave", "delete account"])
def test_its_images_are_deleted(clan, fake_r2, django_capture_on_commit_callbacks, how):
    leader = leader_of(clan)
    for image in ("crest", "banner"):
        key = f"clans/{leader.id}/{image}.webp"
        upload = MediaUpload.objects.create(
            owner=leader, kind=f"clan_{image}", status="ready", result_key=key
        )
        fake_r2.objects[key] = b"image"
        assert Api(leader).patch("alpha", {f"{image}_upload_id": str(upload.id)}).status_code == 200

    with django_capture_on_commit_callbacks(execute=True):
        if how == "disband":
            _disband(leader)
        elif how == "leave":
            Api(leader).post("alpha/leave")
        else:
            leader.delete()

    clan.refresh_from_db()
    assert (clan.status, clan.crest_url, clan.banner_url) == ("disbanded", "", "")
    assert fake_r2.objects == {}


def test_refusals(clan):
    leader = leader_of(clan)
    for name in ("alpha", "", "Beta"):
        assert error(_disband(leader, name)) == (400, "name_mismatch")
    assert error(_disband(add_user(clan, "co_leader"))) == (403, "insufficient_role")
    assert error(_disband(UserFactory())) == (403, "not_a_member")
    assert error(_disband(None)) == (401, "not_authenticated")
    assert error(Api(leader).delete("alpha")) == (422, "validation_error")
    clan.refresh_from_db()
    assert clan.status == "active"
