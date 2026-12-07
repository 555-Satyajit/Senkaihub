import uuid

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.media.models import MediaUpload
from apps.users.models import Follow
from apps.users.tests.factories import UserFactory

User = get_user_model()


@pytest.mark.django_db
def test_get_public_profile_succeeds_without_email():
    User.objects.create_user(
        username="gojo",
        email="gojo@example.com",
        display_name="Satoru Gojo",
        bio="The strongest.",
        avatar_url="/avatars/1.svg",
        is_private=False,
    )
    client = Client()
    res = client.get("/api/users/gojo/profile")
    assert res.status_code == 200
    data = res.json()
    assert data["username"] == "gojo"
    assert data["display_name"] == "Satoru Gojo"
    assert data["bio"] == "The strongest."
    assert data["is_private"] is False
    assert "email" not in data


@pytest.mark.django_db
def test_get_private_profile_blocks_other_users_but_allows_owner():
    owner = User.objects.create_user(username="itachi", email="i@example.com", is_private=True)
    other = User.objects.create_user(username="sasuke", email="s@example.com")

    anon_client = Client()
    assert anon_client.get("/api/users/itachi/profile").status_code == 403

    other_client = Client()
    other_client.force_login(other)
    assert other_client.get("/api/users/itachi/profile").status_code == 403

    owner_client = Client()
    owner_client.force_login(owner)
    assert owner_client.get("/api/users/itachi/profile").status_code == 200


@pytest.mark.django_db
def test_get_unknown_profile_returns_404():
    client = Client()
    assert client.get("/api/users/nobody_here/profile").status_code == 404


@pytest.mark.django_db
def test_patch_profile_requires_auth_and_updates_fields():
    user = User.objects.create_user(username="naruto", email="n@example.com")

    anon_client = Client()
    res = anon_client.patch(
        "/api/users/me/profile",
        data={"bio": "Hokage"},
        content_type="application/json",
    )
    assert res.status_code == 401

    auth_client = Client()
    auth_client.force_login(user)
    res = auth_client.patch(
        "/api/users/me/profile",
        data={"display_name": "Naruto Uzumaki", "bio": "Future Hokage", "is_private": True},
        content_type="application/json",
    )
    assert res.status_code == 200
    data = res.json()
    assert data["display_name"] == "Naruto Uzumaki"
    assert data["bio"] == "Future Hokage"
    assert data["is_private"] is True


def _patch(client, data):
    return client.patch("/api/users/me/profile", data=data, content_type="application/json")


@pytest.mark.django_db
@pytest.mark.parametrize(
    "data",
    [
        {"display_name": None},
        {"display_name": "x" * 51},
        {"bio": "x" * 301},
    ],
)
def test_patch_profile_rejects_null_and_overlong_values(client, data):
    client.force_login(UserFactory())
    res = _patch(client, data)
    assert res.status_code == 422
    assert res.json()["code"] == "validation_error"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("data", "code"),
    [
        ({"avatar_url": "https://evil.example/x.png"}, "invalid_avatar"),
        ({"banner_url": "https://evil.example/x.png"}, "invalid_banner"),
        ({"banner_url": "/banners/99.svg"}, "invalid_banner"),
    ],
)
def test_patch_profile_rejects_unknown_images(client, data, code):
    client.force_login(UserFactory())
    res = _patch(client, data)
    assert res.status_code == 400
    assert res.json()["code"] == code


@pytest.mark.django_db
def test_patch_profile_returns_real_follow_counts(client):
    user = UserFactory()
    for _ in range(2):
        Follow.objects.create(follower=UserFactory(), following=user)
    Follow.objects.create(follower=user, following=UserFactory())
    client.force_login(user)

    res = _patch(client, {"bio": "Hello", "banner_url": "/banners/3.svg"})
    assert res.status_code == 200
    data = res.json()
    assert data["banner_url"] == "/banners/3.svg"
    assert data["followers_count"] == 2
    assert data["following_count"] == 1


@pytest.mark.django_db
def test_patch_profile_refreshes_cached_profile(client):
    user = UserFactory()
    assert client.get(f"/api/users/{user.username}/profile").json()["bio"] == ""
    client.force_login(user)
    _patch(client, {"bio": "Updated"})
    assert client.get(f"/api/users/{user.username}/profile").json()["bio"] == "Updated"


@pytest.mark.django_db
def test_follow_and_unfollow(client):
    me, target = UserFactory(), UserFactory()
    client.force_login(me)

    assert client.post(f"/api/users/{target.username}/follow").status_code == 204
    assert client.get(f"/api/users/{target.username}/profile").json()["is_following"] is True
    assert client.get(f"/api/users/{me.username}/profile").json()["following_count"] == 1

    assert client.delete(f"/api/users/{target.username}/follow").status_code == 204
    assert client.get(f"/api/users/{target.username}/profile").json()["is_following"] is False


@pytest.mark.django_db
def test_follow_rejects_self_private_and_unknown(client):
    me = UserFactory()
    private = UserFactory(is_private=True)
    client.force_login(me)

    assert client.post(f"/api/users/{me.username}/follow").status_code == 400
    res = client.post(f"/api/users/{private.username}/follow")
    assert res.status_code == 403
    assert res.json()["code"] == "private_profile"
    assert not Follow.objects.filter(follower=me, following=private).exists()
    assert client.post("/api/users/nobody_here/follow").status_code == 404


def _ready_banner(owner, fake_r2):
    upload = MediaUpload.objects.create(
        owner=owner,
        kind=MediaUpload.Kind.BANNER,
        status=MediaUpload.Status.READY,
        content_type="image/webp",
        source_key="uploads/x",
        result_key=f"banners/{owner.id}/{uuid.uuid4().hex}.webp",
    )
    fake_r2.objects[upload.result_key] = b"webp"
    return upload, f"https://media.test/{upload.result_key}"


@pytest.mark.django_db
def test_patch_profile_accepts_only_your_own_uploaded_banner(client, fake_r2):
    me, other = UserFactory(), UserFactory()
    _, mine = _ready_banner(me, fake_r2)
    _, theirs = _ready_banner(other, fake_r2)
    client.force_login(me)

    res = _patch(client, {"banner_url": theirs})
    assert res.status_code == 400
    assert res.json()["code"] == "invalid_banner"

    res = _patch(client, {"banner_url": mine})
    assert res.status_code == 200
    assert res.json()["banner_url"] == mine


@pytest.mark.django_db
def test_patch_profile_rejects_your_own_discarded_banner(client, fake_r2):
    me = UserFactory()
    upload, url = _ready_banner(me, fake_r2)
    upload.status = MediaUpload.Status.DISCARDED
    upload.save(update_fields=["status"])
    client.force_login(me)

    res = _patch(client, {"banner_url": url})
    assert res.status_code == 400
    assert res.json()["code"] == "invalid_banner"
    me.refresh_from_db()
    assert me.banner_url == ""


@pytest.mark.django_db
def test_replacing_an_uploaded_banner_deletes_its_file(
    client, fake_r2, django_capture_on_commit_callbacks
):
    me = UserFactory()
    upload, url = _ready_banner(me, fake_r2)
    client.force_login(me)
    _patch(client, {"banner_url": url})

    with django_capture_on_commit_callbacks(execute=True):
        assert _patch(client, {"banner_url": "/banners/2.svg"}).status_code == 200
    upload.refresh_from_db()
    assert upload.status == MediaUpload.Status.DISCARDED
    assert upload.result_key not in fake_r2.objects


@pytest.mark.django_db
def test_new_upload_discards_unsaved_banners_but_keeps_current(
    client, fake_r2, django_capture_on_commit_callbacks
):
    me = UserFactory()
    current, current_url = _ready_banner(me, fake_r2)
    unsaved, _ = _ready_banner(me, fake_r2)
    client.force_login(me)
    _patch(client, {"banner_url": current_url})

    with django_capture_on_commit_callbacks(execute=True):
        res = client.post(
            "/api/media/banner-uploads",
            {"content_type": "image/webp", "size": 100},
            content_type="application/json",
        )
    assert res.status_code == 201
    current.refresh_from_db()
    unsaved.refresh_from_db()
    assert current.status == MediaUpload.Status.READY
    assert unsaved.status == MediaUpload.Status.DISCARDED
    assert unsaved.result_key not in fake_r2.objects
