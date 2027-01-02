from datetime import timedelta

import pytest
from django.utils import timezone

from apps.clans import services
from apps.clans.models import ClanEvent
from apps.clans.tests.api_client import Api, error
from apps.clans.tests.factories import ClanFactory, add_user, leader_of, make_clan
from apps.media.models import MediaUpload
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def clan():
    return make_clan(name="Alpha", slug="alpha", tag="ALP", motto="Old")


@pytest.fixture
def leader(clan):
    return Api(leader_of(clan))


def test_partial_edit(clan, leader):
    res = leader.patch("alpha", {"name": "Beta & Co", "join_policy": "open", "motto": "Old"})
    assert res.status_code == 200
    data = res.json()
    # The address and tag stay the same after a rename.
    assert (data["name"], data["slug"], data["tag"]) == ("Beta & Co", "alpha", "ALP")
    assert (data["join_policy"], data["motto"]) == ("open", "Old")
    event = ClanEvent.objects.get()
    assert (event.kind, event.details) == ("updated", {"fields": ["join_policy", "name"]})


def test_nothing_changed_records_nothing(clan, leader):
    assert leader.patch("alpha", {"motto": " Old "}).status_code == 200
    assert leader.patch("alpha", {}).status_code == 200
    assert not ClanEvent.objects.exists()


def test_slug_and_tag_never_change(clan, leader):
    leader.patch("alpha", {"tag": "NEW", "slug": "new-slug", "motto": "New"})
    clan.refresh_from_db()
    assert (clan.slug, clan.tag, clan.motto) == ("alpha", "ALP", "New")


def test_role_titles_are_replaced_as_a_whole(clan, leader):
    leader.patch("alpha", {"role_titles": {"leader": "King", "member": "Knight"}})
    data = leader.patch("alpha", {"role_titles": {"leader": "Queen", "member": ""}}).json()
    assert data["role_titles"] == {"leader": "Queen"}


@pytest.mark.parametrize(
    ("role", "allowed"), [("co_leader", True), ("officer", False), ("member", False)]
)
def test_who_may_edit(clan, role, allowed):
    res = Api(add_user(clan, role)).patch("alpha", {"motto": "New"})
    if allowed:
        assert res.status_code == 200
    else:
        assert error(res) == (403, "insufficient_role")


def test_outsiders(clan):
    change = {"motto": "New"}
    assert error(Api().patch("alpha", change)) == (401, "not_authenticated")
    assert error(Api(UserFactory()).patch("alpha", change)) == (403, "not_a_member")
    assert error(Api(add_user(make_clan(), "co_leader")).patch("alpha", change)) == (
        403,
        "not_a_member",
    )
    assert error(Api(UserFactory()).patch("nope", change)) == (404, "clan_not_found")


def test_suspended_clan_cannot_be_edited(clan, leader):
    clan.status = "suspended"
    clan.save()
    assert error(leader.patch("alpha", {"motto": "New"})) == (403, "clan_suspended")


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"name": "x"}, (400, "invalid_name")),
        ({"motto": "fuck"}, (400, "not_allowed")),
        ({"name": None}, (422, "validation_error")),
        ({"focus": "singing"}, (400, "invalid_focus")),
        ({"focus": None}, (422, "validation_error")),
    ],
)
def test_validation(clan, leader, change, code):
    assert error(leader.patch("alpha", change)) == code


def test_name_taken(clan, leader, monkeypatch):
    ClanFactory(name="Beta")
    assert error(leader.patch("alpha", {"name": "BETA"})) == (409, "name_taken")
    # The same when the other clan commits right after the check.
    monkeypatch.setattr(services, "check_name_free", lambda name, clan=None: None)
    assert error(leader.patch("alpha", {"name": "BETA"})) == (409, "name_taken")


def test_own_name_in_another_case_and_released_names_are_free(clan, leader):
    assert leader.patch("alpha", {"name": "ALPHA"}).json()["name"] == "ALPHA"
    ClanFactory(name="Beta", status="disbanded", disbanded_at=timezone.now() - timedelta(days=91))
    assert leader.patch("alpha", {"name": "Beta"}).status_code == 200


def _upload(owner, kind="clan_crest", **fields):
    upload = MediaUpload.objects.create(
        owner=owner, kind=kind, content_type="image/png", status="ready", **fields
    )
    upload.result_key = f"clans/{owner.id}/{upload.id.hex}.webp"
    upload.save()
    return upload


@pytest.mark.usefixtures("clan_focus")
def test_create_with_images(fake_r2):
    user = UserFactory(trust_level=1)
    crest, banner = _upload(user), _upload(user, "clan_banner")
    body = {
        "name": "Beta",
        "tag": "BE",
        "crest_upload_id": str(crest.id),
        "banner_upload_id": str(banner.id),
    }
    data = Api(user).post(data=body).json()
    assert data["crest_url"] == f"https://media.test/{crest.result_key}"
    assert data["banner_url"] == f"https://media.test/{banner.result_key}"
    crest.refresh_from_db()
    assert crest.claimed_at is not None


def test_a_refused_create_leaves_the_upload_usable(fake_r2):
    user = UserFactory(trust_level=1)
    ClanFactory(name="Beta")
    crest = str(_upload(user).id)
    body = {"name": "Beta", "tag": "BE", "crest_upload_id": crest}
    assert error(Api(user).post(data=body)) == (409, "name_taken")
    assert Api(user).post(data={**body, "name": "Gamma"}).status_code == 201


@pytest.mark.parametrize("image", ["crest", "banner"])
def test_uploads_that_cannot_be_used(clan, leader, fake_r2, image):
    owner, kind = leader_of(clan), f"clan_{image}"
    other_kind = "clan_banner" if image == "crest" else "clan_crest"
    refused = [
        _upload(UserFactory(), kind),
        _upload(owner, other_kind),
        _upload(owner, "post"),
        _upload(owner, kind, claimed_at=timezone.now()),
    ]
    unfinished = _upload(owner, kind)
    MediaUpload.objects.filter(pk=unfinished.pk).update(status="processing")
    field = f"{image}_upload_id"
    for upload in (*refused, unfinished):
        res = leader.patch("alpha", {field: str(upload.id), "motto": "New"})
        assert error(res) == (400, "invalid_image_upload")
        assert list(res.json()["fields"]) == [field]
    clan.refresh_from_db()
    assert (clan.crest_url, clan.banner_url, clan.motto) == ("", "", "Old")


def test_replacing_and_removing_an_image_deletes_the_old_file(
    clan, leader, fake_r2, django_capture_on_commit_callbacks
):
    first, second = _upload(leader_of(clan)), _upload(leader_of(clan))
    fake_r2.objects = {first.result_key: b"1", second.result_key: b"2"}

    def patch(upload_id):
        with django_capture_on_commit_callbacks(execute=True):
            return leader.patch("alpha", {"crest_upload_id": upload_id}).json()["crest_url"]

    assert patch(str(first.id)).endswith(first.result_key)
    assert patch(str(first.id)).endswith(first.result_key)  # sent twice: nothing happens
    assert len(fake_r2.objects) == 2
    assert patch(str(second.id)).endswith(second.result_key)
    assert list(fake_r2.objects) == [second.result_key]
    assert patch(None) == ""
    assert patch(None) == ""
    assert fake_r2.objects == {}
    changes = ClanEvent.objects.values_list("details", flat=True)
    assert list(changes) == [{"fields": ["crest"]}] * 3


def test_an_image_can_be_removed_after_its_uploader_deleted_their_account(clan, fake_r2):
    helper = add_user(clan, "co_leader")
    crest = str(_upload(helper).id)
    Api(helper).patch("alpha", {"crest_upload_id": crest})
    helper.delete()
    leader = Api(leader_of(clan))
    assert leader.get("alpha").json()["crest_url"]
    assert leader.patch("alpha", {"crest_upload_id": None}).json()["crest_url"] == ""


def test_other_edits_leave_images_alone(clan, leader, fake_r2):
    crest = _upload(leader_of(clan))
    leader.patch("alpha", {"crest_upload_id": str(crest.id)})
    assert leader.patch("alpha", {"motto": "New"}).json()["crest_url"]
