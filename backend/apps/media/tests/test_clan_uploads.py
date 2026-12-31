"""Tests for clan crest and banner uploads. clans/tests/test_edit.py covers using them."""

from datetime import timedelta
from io import BytesIO

import pytest
from botocore.exceptions import EndpointConnectionError
from django.conf import settings
from django.utils import timezone
from PIL import Image

from apps.media import images, scanners, services, storage
from apps.media.models import MediaUpload
from apps.media.scanners import ScannerUnavailable, UploadRejected, nsfw
from apps.media.tasks import MAX_RETRIES, process_clan_upload_task, purge_discarded_banners_task
from apps.media.tests.images import image_bytes, png_declaring
from apps.users.tests.factories import UserFactory

URL = "/api/media/clan-uploads"

pytestmark = pytest.mark.django_db


@pytest.fixture
def user_client(client):
    client.user = UserFactory()
    client.force_login(client.user)
    return client


def _start(client, kind="crest", size=1000, content_type="image/jpeg"):
    return client.post(
        URL,
        {"kind": kind, "content_type": content_type, "size": size},
        content_type="application/json",
    )


@pytest.fixture
def upload_image(user_client, fake_r2, django_capture_on_commit_callbacks):
    """Upload an image through the API, run the task, and return the final status body."""

    def upload(data: bytes, kind="crest") -> dict:
        upload = MediaUpload.objects.get(pk=_start(user_client, kind).json()["id"])
        fake_r2.objects[upload.source_key] = data
        with django_capture_on_commit_callbacks(execute=True):
            res = user_client.post(f"{URL}/{upload.id}/confirm")
        assert res.status_code == 202
        return user_client.get(f"{URL}/{upload.id}").json()

    return upload


@pytest.mark.parametrize("kind", ["crest", "banner"])
def test_start(user_client, fake_r2, kind):
    res = _start(user_client, kind, size=1234)
    assert res.status_code == 201
    upload = MediaUpload.objects.get()
    assert (upload.kind, upload.owner) == (f"clan_{kind}", user_client.user)
    assert upload.source_key == f"uploads/clan_{kind}s/{user_client.user.id}/{upload.id.hex}"
    assert "length=1234" in res.json()["upload_url"]
    assert user_client.get(f"{URL}/{upload.id}").json() == {
        "id": str(upload.id),
        "status": "pending",
        "image_url": None,
        "error_code": None,
        "error_message": None,
    }


def test_start_refusals(user_client, client, fake_r2):
    def code(res):
        return res.status_code, res.json()["code"]

    assert code(_start(user_client, content_type="image/gif")) == (400, "unsupported_type")
    too_big = settings.MEDIA_BANNER_MAX_BYTES + 1
    assert code(_start(user_client, size=too_big)) == (400, "file_too_large")
    assert code(_start(user_client, kind="post")) == (422, "validation_error")
    client.force_login(UserFactory(onboarded_at=None))
    assert code(_start(client)) == (403, "onboarding_required")
    client.logout()
    assert code(_start(client)) == (401, "not_authenticated")


def test_quota_is_per_kind(user_client, fake_r2, monkeypatch):
    monkeypatch.setattr(services, "UPLOADS_PER_HOUR", 1)
    assert _start(user_client, "crest").status_code == 201
    assert _start(user_client, "crest").json()["code"] == "too_many_uploads"
    assert _start(user_client, "banner").status_code == 201


def test_uploads_are_private_to_their_owner_and_kind(user_client, client, fake_r2):
    upload_id = _start(user_client).json()["id"]
    banner = user_client.post(
        "/api/media/banner-uploads",
        {"content_type": "image/png", "size": 10},
        content_type="application/json",
    ).json()["id"]
    assert user_client.get(f"{URL}/{banner}").status_code == 404
    assert user_client.get(f"/api/media/post-uploads/{upload_id}").status_code == 404
    client.force_login(UserFactory())
    assert client.get(f"{URL}/{upload_id}").status_code == 404
    assert client.post(f"{URL}/{upload_id}/confirm").status_code == 404


def test_crest_becomes_a_512_square_without_stretching(upload_image, fake_r2):
    # A 1600×900 picture whose middle 900×900 is blue, between red sides.
    picture = Image.new("RGB", (1600, 900), "red")
    picture.paste("blue", (350, 0, 1250, 900))
    out = BytesIO()
    picture.save(out, "PNG")
    body = upload_image(out.getvalue())
    assert body["status"] == "ready"

    upload = MediaUpload.objects.get()
    key = f"clans/{upload.owner_id}/{upload.id.hex}.webp"
    assert body["image_url"] == f"https://media.test/{key}"
    assert (upload.width, upload.height, upload.thumb_key) == (512, 512, "")
    assert list(fake_r2.objects) == [key]  # the original is gone
    crest = Image.open(BytesIO(fake_r2.objects[key]))
    assert (crest.format, crest.size) == ("WEBP", (512, 512))
    # Cropped, so only the blue middle is left, right up to the corners.
    for corner in ((4, 4), (507, 4), (4, 507), (507, 507)):
        red, _, blue = crest.convert("RGB").getpixel(corner)
        assert blue > 200 and red < 60


def test_small_crests_are_enlarged_to_the_same_size(upload_image):
    assert upload_image(image_bytes((256, 256)))["status"] == "ready"
    assert MediaUpload.objects.get().width == 512


def test_banner_uses_the_profile_banner_crop(upload_image, fake_r2):
    assert upload_image(image_bytes((2000, 900)), "banner")["status"] == "ready"
    upload = MediaUpload.objects.get()
    assert (upload.width, upload.height) == (1600, 400)
    assert Image.open(BytesIO(fake_r2.objects[upload.result_key])).size == (1600, 400)


@pytest.mark.parametrize(
    ("kind", "data", "code", "words"),
    [
        ("crest", image_bytes((900, 255)), "image_too_small", "256×256"),
        ("banner", image_bytes((700, 300)), "image_too_small", "800×200"),
        ("crest", image_bytes((300, 300), fmt="GIF", mode="P"), "invalid_image", "JPEG"),
        ("crest", png_declaring(8000, 8000), "image_too_large", "pixels"),
        ("banner", b"not an image", "invalid_image", "JPEG"),
    ],
)
def test_bad_images_fail_with_a_message_for_their_kind(
    upload_image, fake_r2, kind, data, code, words
):
    body = upload_image(data, kind)
    assert (body["status"], body["error_code"], body["image_url"]) == ("failed", code, None)
    assert words in body["error_message"]
    assert fake_r2.objects == {}


@pytest.mark.parametrize("kind", ["crest", "banner"])
def test_nsfw_images_are_refused(upload_image, fake_r2, settings, monkeypatch, kind):
    def reject(upload, data, image):
        raise UploadRejected("nsfw_rejected", "Not allowed.")

    monkeypatch.setattr(nsfw, "scan_nsfw", reject)
    assert upload_image(image_bytes(), kind)["status"] == "ready"  # the scan is off by default
    settings.MEDIA_NSFW_SCAN_ENABLED = True
    body = upload_image(image_bytes(), kind)
    assert (body["status"], body["error_code"]) == ("failed", "nsfw_rejected")
    assert body["error_message"] == "Not allowed."
    assert len(fake_r2.objects) == 1  # only the first one's


def test_an_unreachable_scanner_never_publishes(upload_image, fake_r2, settings, monkeypatch):
    calls = []

    def unavailable(upload, data, image):
        calls.append(upload.id)
        raise ScannerUnavailable("nsfw")

    settings.MEDIA_NSFW_SCAN_ENABLED = True
    monkeypatch.setattr(nsfw, "scan_nsfw", unavailable)
    monkeypatch.setitem(process_clan_upload_task.app.conf, "task_eager_propagates", False)
    body = upload_image(image_bytes())
    assert (body["status"], body["error_code"]) == ("failed", "scan_unavailable")
    assert len(calls) == MAX_RETRIES + 1
    assert fake_r2.objects == {}


def test_post_scanners_do_not_run(upload_image, monkeypatch):
    def fail(*args):
        raise UploadRejected("post_only", "Only for posts.")

    monkeypatch.setattr(scanners, "POST_UPLOAD_SCANNERS", [fail])
    assert upload_image(image_bytes())["status"] == "ready"


def test_unclaimed_uploads_are_discarded_after_a_day(upload_image, fake_r2, monkeypatch):
    ids = [upload_image(image_bytes(), kind)["id"] for kind in ("crest", "banner", "crest")]
    claimed = MediaUpload.objects.filter(pk=ids[2])
    claimed.update(claimed_at=timezone.now())
    purge_discarded_banners_task()
    assert MediaUpload.objects.filter(status="ready").count() == 3

    MediaUpload.objects.update(created_at=timezone.now() - timedelta(hours=25))
    purge_discarded_banners_task()
    assert set(MediaUpload.objects.values_list("status", flat=True)) == {"discarded", "ready"}
    assert claimed.get().status == "ready"
    assert list(fake_r2.objects) == [claimed.get().result_key]


def test_a_failed_delete_is_retried_by_the_hourly_task(
    upload_image, fake_r2, monkeypatch, django_capture_on_commit_callbacks
):
    upload = MediaUpload.objects.get(pk=upload_image(image_bytes())["id"])

    def unreachable(key, *, private=False):
        raise EndpointConnectionError(endpoint_url="https://r2.test")

    monkeypatch.setattr(storage, "delete", unreachable)
    with django_capture_on_commit_callbacks(execute=True):
        services.discard_clan_uploads([upload])
    assert upload.result_key in fake_r2.objects

    monkeypatch.setattr(storage, "delete", fake_r2.delete)
    purge_discarded_banners_task()
    assert fake_r2.objects == {}
    upload.refresh_from_db()
    assert (upload.status, upload.result_key) == ("discarded", "")


def test_discard_only_touches_clan_images():
    post = MediaUpload.objects.create(
        owner=UserFactory(), kind="post", content_type="image/png", status="ready"
    )
    services.discard_clan_uploads([post])
    post.refresh_from_db()
    assert post.status == "ready"


def test_transparent_crests_are_flattened():
    crest = images.encode_clan_crest(Image.new("RGBA", (300, 300), (0, 0, 0, 0)))
    pixel = Image.open(BytesIO(crest.full)).convert("RGB").getpixel((0, 0))
    assert all(abs(got - want) <= 3 for got, want in zip(pixel, images.FLATTEN_COLOR, strict=True))
