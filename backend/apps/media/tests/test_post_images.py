import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.media import images, services
from apps.media.tests.images import image_bytes, png_declaring
from apps.users.tests.factories import UserFactory

URL = "/api/media/post-image"


@pytest.fixture
def user_client(client):
    user = UserFactory()
    client.force_login(user)
    client.user = user
    return client


def _upload(client, data: bytes, name="photo.jpg"):
    return client.post(URL, {"file": SimpleUploadedFile(name, data)})


@pytest.mark.django_db
def test_post_image_is_stored_as_webp_under_the_users_prefix(user_client, fake_r2):
    res = _upload(user_client, image_bytes(size=(2400, 1200), exif_make="SecretCam"))
    assert res.status_code == 201
    body = res.json()
    prefix = f"https://media.test/posts/{user_client.user.id}/"
    assert body["url"].startswith(prefix)
    assert body["thumbnail_url"].startswith(prefix)
    assert body["blur_data_url"].startswith("data:image/webp;base64,")
    assert len(fake_r2.objects) == 2
    assert all(b"SecretCam" not in data for data in fake_r2.objects.values())


@pytest.mark.django_db
def test_post_image_rejects_unsupported_format(user_client, fake_r2):
    res = _upload(user_client, image_bytes(size=(100, 100), fmt="GIF", mode="P"), "a.gif")
    assert res.status_code == 400
    assert res.json()["code"] == "invalid_image"
    assert fake_r2.objects == {}


@pytest.mark.django_db
def test_post_image_rejects_too_many_pixels_before_decoding(user_client, fake_r2, monkeypatch):
    monkeypatch.setattr(images, "MAX_PIXELS", 100 * 100)
    res = _upload(user_client, image_bytes(size=(200, 200)))
    assert res.status_code == 400
    assert res.json()["code"] == "image_too_large"


@pytest.mark.django_db
def test_post_image_rejects_png_declaring_over_48_megapixels(user_client, fake_r2):
    # Header-only PNG: decoding would fail as invalid_image, so this code proves it never decoded.
    res = _upload(user_client, png_declaring(8000, 6001), "huge.png")
    assert res.status_code == 400
    assert res.json()["code"] == "image_too_large"
    assert fake_r2.objects == {}


@pytest.mark.django_db
def test_post_image_uploads_are_rate_limited(user_client, fake_r2, monkeypatch):
    monkeypatch.setattr(services, "POST_IMAGES_PER_HOUR", 2)
    data = image_bytes(size=(50, 50))
    assert [_upload(user_client, data).status_code for _ in range(3)] == [201, 201, 429]


@pytest.mark.django_db
def test_post_image_requires_login(client, fake_r2):
    assert _upload(client, image_bytes(size=(50, 50))).status_code == 401
