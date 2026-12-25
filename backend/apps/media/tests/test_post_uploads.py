"""Tests for post image uploads: presigned PUT, scanners, and Celery processing."""

import logging
from datetime import timedelta
from io import BytesIO

import pytest
from botocore.exceptions import EndpointConnectionError
from django.conf import settings
from django.utils import timezone
from PIL import Image, ImageCms

from apps.media import images, scanners, services, storage
from apps.media.models import MediaUpload
from apps.media.scanners import UploadRejected
from apps.media.tasks import (
    MAX_RETRIES,
    process_post_upload_task,
    purge_discarded_banners_task,
)
from apps.media.tests.images import image_bytes, png_declaring
from apps.users.tests.factories import UserFactory

URL = "/api/media/post-uploads"
BANNER_URL = "/api/media/banner-uploads"


@pytest.fixture
def user_client(client):
    user = UserFactory()
    client.force_login(user)
    client.user = user
    return client


def _start(client, size=1000, content_type="image/jpeg", url=URL):
    return client.post(
        url, {"content_type": content_type, "size": size}, content_type="application/json"
    )


@pytest.mark.django_db
def test_post_uploads_have_their_own_kind_and_limits():
    upload = MediaUpload.objects.create(
        owner=UserFactory(), kind=MediaUpload.Kind.POST, content_type="image/png", source_key="x"
    )
    upload.full_clean()
    assert (upload.thumb_key, upload.blur_data_url, upload.error_message) == ("", "", "")
    assert settings.MEDIA_POST_MAX_BYTES == 10 * 1024 * 1024
    assert settings.POST_UPLOADS_PER_HOUR == 30


@pytest.mark.django_db
def test_start_returns_a_presigned_url_for_the_original(user_client, fake_r2):
    res = _start(user_client, size=1234, content_type="image/png")
    assert res.status_code == 201
    body = res.json()
    upload = MediaUpload.objects.get(pk=body["id"])
    assert (upload.kind, upload.status) == ("post", "pending")
    assert upload.source_key == f"uploads/posts/{user_client.user.id}/{upload.id.hex}"
    assert upload.source_key in body["upload_url"] and "length=1234" in body["upload_url"]
    assert body["headers"] == {"Content-Type": "image/png"}
    assert body["expires_in"] == services.UPLOAD_URL_TTL
    assert user_client.get(f"{URL}/{upload.id}").json() == {
        "id": str(upload.id),
        "status": "pending",
        "image_url": None,
        "thumbnail_url": None,
        "blur_data_url": None,
        "ai_metadata_detected": False,
        "error_code": None,
        "error_message": None,
    }


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("content_type", "size", "code"),
    [
        ("image/gif", 100, "unsupported_type"),
        ("image/jpeg", 10 * 1024 * 1024 + 1, "file_too_large"),
    ],
)
def test_start_rejects_bad_files(user_client, fake_r2, content_type, size, code):
    res = _start(user_client, size=size, content_type=content_type)
    assert (res.status_code, res.json()["code"]) == (400, code)
    assert not MediaUpload.objects.exists()


@pytest.mark.django_db
def test_endpoints_need_login_and_writes_need_onboarding(client, fake_r2):
    assert _start(client).status_code == 401
    client.force_login(UserFactory(onboarded_at=None))
    res = _start(client)
    assert (res.status_code, res.json()["code"]) == (403, "onboarding_required")


@pytest.mark.django_db
def test_quota_is_per_kind_and_checked_under_the_owner_lock(
    user_client, fake_r2, settings, monkeypatch
):
    settings.POST_UPLOADS_PER_HOUR = 2
    order = []
    real_lock, real_count = services._lock_owner, services.selectors.uploads_started_since
    monkeypatch.setattr(services, "_lock_owner", lambda o: order.append("lock") or real_lock(o))
    monkeypatch.setattr(
        services.selectors,
        "uploads_started_since",
        lambda *args: order.append("count") or real_count(*args),
    )
    assert _start(user_client).status_code == 201
    assert order == ["lock", "count"]
    assert _start(user_client).status_code == 201
    res = _start(user_client)
    assert (res.status_code, res.json()["code"]) == (429, "too_many_uploads")
    # Post uploads don't use up the banner quota, and last hour's don't count.
    assert _start(user_client, url=BANNER_URL).status_code == 201
    MediaUpload.objects.update(created_at=timezone.now() - timedelta(minutes=61))
    assert _start(user_client).status_code == 201


@pytest.mark.django_db
def test_confirm_twice_queues_one_task(user_client, fake_r2, django_capture_on_commit_callbacks):
    upload_id = _start(user_client).json()["id"]
    with django_capture_on_commit_callbacks() as callbacks:
        first = user_client.post(f"{URL}/{upload_id}/confirm")
        second = user_client.post(f"{URL}/{upload_id}/confirm")
    assert (first.status_code, second.status_code) == (202, 202)
    assert first.json()["status"] == "processing"
    assert len(callbacks) == 1


@pytest.mark.django_db
def test_uploads_are_only_reachable_by_their_owner_and_kind(user_client, client, fake_r2):
    upload_id = _start(user_client).json()["id"]
    for url in (f"{BANNER_URL}/{upload_id}", f"{URL}/00000000-0000-0000-0000-000000000000"):
        assert user_client.get(url).status_code == 404
        assert user_client.post(f"{url}/confirm").status_code == 404
    client.force_login(UserFactory())
    assert client.get(f"{URL}/{upload_id}").status_code == 404
    assert client.post(f"{URL}/{upload_id}/confirm").status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("status", "field", "timeout"),
    [
        ("pending", "created_at", services.PENDING_TIMEOUT),
        ("processing", "updated_at", services.PROCESSING_TIMEOUT),
    ],
)
def test_stuck_uploads_time_out_and_lose_their_original(
    user_client, fake_r2, status, field, timeout
):
    upload_id = _start(user_client).json()["id"]
    upload = MediaUpload.objects.get(pk=upload_id)
    fake_r2.objects[upload.source_key] = b"original"
    late = timezone.now() - timeout - timedelta(seconds=1)
    MediaUpload.objects.filter(pk=upload_id).update(**{"status": status, field: late})
    body = user_client.get(f"{URL}/{upload_id}").json()
    assert (body["status"], body["error_code"]) == ("failed", "timed_out")
    assert body["error_message"]
    assert fake_r2.objects == {}


# --- Processing and scanners ---


@pytest.fixture
def register(monkeypatch):
    def register(*new):
        monkeypatch.setattr(scanners, "POST_UPLOAD_SCANNERS", list(new))

    return register


@pytest.fixture
def process(user_client, fake_r2, django_capture_on_commit_callbacks):
    """Start, PUT, and confirm an image, run the task, and return (status body, upload)."""

    def process(data: bytes):
        upload_id = _start(user_client, size=len(data)).json()["id"]
        fake_r2.objects[MediaUpload.objects.get(pk=upload_id).source_key] = data
        with django_capture_on_commit_callbacks(execute=True):
            assert user_client.post(f"{URL}/{upload_id}/confirm").status_code == 202
        upload = MediaUpload.objects.get(pk=upload_id)
        return user_client.get(f"{URL}/{upload_id}").json(), upload

    return process


@pytest.mark.django_db
def test_full_flow_ends_ready_with_three_urls(process, fake_r2):
    body, upload = process(image_bytes((2400, 1200), exif_make="SecretCam"))
    base = f"posts/{upload.owner_id}/{upload.id.hex}"
    assert body == {
        "id": str(upload.id),
        "status": "ready",
        "image_url": f"https://media.test/{base}.webp",
        "thumbnail_url": f"https://media.test/{base}_thumb.webp",
        "blur_data_url": upload.blur_data_url,
        "ai_metadata_detected": False,
        "error_code": None,
        "error_message": None,
    }
    assert body["blur_data_url"].startswith("data:image/webp;base64,")
    assert (upload.width, upload.height) == (1600, 800)
    # Only the results are left: the original is gone.
    assert set(fake_r2.objects) == {f"{base}.webp", f"{base}_thumb.webp"}
    assert Image.open(BytesIO(fake_r2.objects[f"{base}_thumb.webp"])).size == (480, 240)
    for key, data in fake_r2.objects.items():
        assert b"SecretCam" not in data
        assert fake_r2.meta[key]["content_type"] == "image/webp"
        assert "immutable" in fake_r2.meta[key]["cache_control"]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("data", "code"),
    [(b"not an image", "invalid_image"), (png_declaring(8000, 6001), "image_too_large")],
)
def test_unreadable_images_fail(process, fake_r2, data, code):
    body, _ = process(data)
    assert (body["status"], body["error_code"]) == ("failed", code)
    assert body["error_message"] and body["image_url"] is None
    assert fake_r2.objects == {}


@pytest.mark.django_db
def test_confirm_without_a_put_fails_as_missing(
    user_client, fake_r2, django_capture_on_commit_callbacks
):
    upload_id = _start(user_client).json()["id"]
    with django_capture_on_commit_callbacks(execute=True):
        user_client.post(f"{URL}/{upload_id}/confirm")
    assert user_client.get(f"{URL}/{upload_id}").json()["error_code"] == "upload_missing"


@pytest.mark.django_db
def test_scanners_see_the_original_bytes_and_their_own_image_copy(process, register):
    data = image_bytes((1000, 500), exif_make="SecretCam")
    seen = []

    def shrinks_in_place(upload, original, image):
        seen.append((upload.kind, original, image.size))
        image.thumbnail((8, 8))

    register(shrinks_in_place, shrinks_in_place)
    body, upload = process(data)
    assert seen == [("post", data, (1000, 500))] * 2
    assert body["status"] == "ready"
    assert (upload.width, upload.height) == (1000, 500)


@pytest.mark.django_db
def test_a_scanner_can_reject_the_upload(process, register, fake_r2):
    def reject(upload, data, image):
        raise UploadRejected("x", "Not allowed here.")

    register(reject)
    body, _ = process(image_bytes())
    assert (body["status"], body["error_code"]) == ("failed", "x")
    assert body["error_message"] == "Not allowed here."
    assert fake_r2.objects == {}  # no WebP written, original deleted


@pytest.mark.django_db
def test_a_crashing_scanner_is_logged_and_skipped(process, register, caplog):
    ran = []

    def crash(upload, data, image):
        raise ValueError("bug")

    register(crash, lambda *args: ran.append(True))
    with caplog.at_level(logging.ERROR, logger="apps.media.scanners"):
        body, _ = process(image_bytes())
    assert body["status"] == "ready"
    assert ran == [True]
    assert "skipping it" in caplog.text


def _processing(user_client, fake_r2) -> MediaUpload:
    upload = MediaUpload.objects.get(pk=_start(user_client).json()["id"])
    fake_r2.objects[upload.source_key] = image_bytes()
    MediaUpload.objects.filter(pk=upload.pk).update(status=MediaUpload.Status.PROCESSING)
    return upload


@pytest.mark.django_db
def test_storage_outage_retries_then_fails_without_leftovers(user_client, fake_r2, monkeypatch):
    class RetryScheduled(Exception):
        pass

    def retry(exc, countdown):
        raise RetryScheduled(countdown)

    def thumbnail_upload_fails(key, *args, **kwargs):
        if key.endswith("_thumb.webp"):
            raise EndpointConnectionError(endpoint_url="https://r2.test")
        fake_r2.upload(key, *args, **kwargs)

    monkeypatch.setattr(storage, "upload", thumbnail_upload_fails)
    monkeypatch.setattr(process_post_upload_task, "retry", retry)
    upload = _processing(user_client, fake_r2)

    process_post_upload_task.push_request(retries=1)
    try:
        with pytest.raises(RetryScheduled) as scheduled:
            process_post_upload_task.run(str(upload.pk))
    finally:
        process_post_upload_task.pop_request()
    assert scheduled.value.args == (2,)
    # Nothing is deleted yet: the retry needs the original and overwrites the rest.
    assert upload.source_key in fake_r2.objects

    process_post_upload_task.push_request(retries=MAX_RETRIES)
    try:
        process_post_upload_task.run(str(upload.pk))
    finally:
        process_post_upload_task.pop_request()
    assert user_client.get(f"{URL}/{upload.pk}").json()["error_code"] == "processing_error"
    assert fake_r2.objects == {}


@pytest.mark.django_db
@pytest.mark.parametrize("other_delivery_won", [True, False])
def test_losing_the_race_deletes_only_unreferenced_files(
    user_client, fake_r2, monkeypatch, other_delivery_won
):
    upload = _processing(user_client, fake_r2)

    def upload_then_lose(key, *args, **kwargs):
        fake_r2.upload(key, *args, **kwargs)
        if not key.endswith("_thumb.webp"):
            return
        if other_delivery_won:
            MediaUpload.objects.filter(pk=upload.pk).update(status=MediaUpload.Status.READY)
        else:
            services.fail_upload(upload.pk, "timed_out")

    monkeypatch.setattr(storage, "upload", upload_then_lose)
    services.process_post_upload(upload.pk)
    assert len(fake_r2.objects) == (2 if other_delivery_won else 0)
    upload.refresh_from_db()
    assert bool(upload.result_key) == bool(upload.thumb_key) == other_delivery_won


@pytest.mark.django_db
def test_a_failing_delivery_keeps_files_another_is_about_to_publish(
    user_client, fake_r2, monkeypatch
):
    """A writes both files and pauses, B's thumbnail PUT fails, then A becomes ready."""
    upload = _processing(user_client, fake_r2)
    delivery_b_started = False

    def upload_file(key, *args, **kwargs):
        nonlocal delivery_b_started
        if delivery_b_started and key.endswith("_thumb.webp"):
            raise EndpointConnectionError(endpoint_url="https://r2.test")
        fake_r2.upload(key, *args, **kwargs)
        if key.endswith("_thumb.webp"):
            delivery_b_started = True
            with pytest.raises(EndpointConnectionError):
                services.process_post_upload(upload.pk)

    monkeypatch.setattr(storage, "upload", upload_file)
    services.process_post_upload(upload.pk)
    assert delivery_b_started
    upload.refresh_from_db()
    assert upload.status == MediaUpload.Status.READY
    assert set(fake_r2.objects) == {upload.result_key, upload.thumb_key}
    services.fail_upload(upload.pk, "processing_error")  # B's retries run out
    services.purge_leftover_files()
    assert set(fake_r2.objects) == {upload.result_key, upload.thumb_key}


@pytest.mark.django_db
def test_files_that_could_not_be_deleted_are_retried_by_the_purge(
    user_client, fake_r2, monkeypatch
):
    def down(*args, **kwargs):
        raise EndpointConnectionError(endpoint_url="https://r2.test")

    def thumbnail_upload_fails(key, *args, **kwargs):
        if key.endswith("_thumb.webp"):
            down()
        fake_r2.upload(key, *args, **kwargs)

    upload = _processing(user_client, fake_r2)
    monkeypatch.setattr(storage, "upload", thumbnail_upload_fails)
    with monkeypatch.context() as outage:
        outage.setattr(storage, "delete", down)
        with pytest.raises(EndpointConnectionError):
            services.process_post_upload(upload.pk)
        services.fail_upload(upload.pk, "processing_error")
    upload.refresh_from_db()
    assert upload.result_key in fake_r2.objects  # still owed a delete

    services.purge_leftover_files()
    assert not any(key.startswith("posts/") for key in fake_r2.objects)
    upload.refresh_from_db()
    assert (upload.result_key, upload.thumb_key) == ("", "")


@pytest.mark.django_db
def test_a_broker_outage_puts_the_upload_back_to_pending(
    user_client, fake_r2, monkeypatch, django_capture_on_commit_callbacks
):
    def broker_down(*args, **kwargs):
        raise ConnectionError("broker unreachable")

    monkeypatch.setattr(process_post_upload_task, "delay", broker_down)
    upload_id = _start(user_client).json()["id"]
    with django_capture_on_commit_callbacks(execute=True):
        user_client.post(f"{URL}/{upload_id}/confirm")
    assert MediaUpload.objects.get(pk=upload_id).status == MediaUpload.Status.PENDING


# --- images.encode_post ---


def _encode(data: bytes) -> images.PostImages:
    return images.encode_post(images.open_image(data))


def _open(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data))


def _png(image: Image.Image, **kwargs) -> bytes:
    out = BytesIO()
    image.save(out, "PNG", **kwargs)
    return out.getvalue()


def test_small_images_are_not_enlarged():
    result = _encode(image_bytes((300, 200)))
    assert (result.width, result.height) == (300, 200)
    assert _open(result.full).size == _open(result.thumb).size == (300, 200)


def test_transparency_is_kept_including_palette_pngs():
    rgba = _encode(_png(Image.new("RGBA", (50, 50), (255, 0, 0, 0))))
    palette = _encode(_png(Image.new("P", (50, 50), 0), transparency=0))
    for result in (rgba, palette):
        assert _open(result.full).convert("RGBA").getpixel((5, 5))[3] == 0


def test_rgb_profile_is_kept_and_exif_and_xmp_are_dropped():
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    exif = Image.Exif()
    exif[0x010F] = "SecretCam"
    out = BytesIO()
    Image.new("RGB", (600, 600), "red").save(
        out, "WEBP", icc_profile=icc, exif=exif.tobytes(), xmp=b"<x>SecretXmp</x>"
    )
    result = _encode(out.getvalue())
    for data in (result.full, result.thumb):
        assert _open(data).info["icc_profile"] == icc
        assert b"SecretCam" not in data and b"SecretXmp" not in data


def test_very_tall_images_shrink_to_what_webp_can_store():
    result = _encode(_png(Image.new("RGB", (400, 20_000), "red")))
    assert result.height == images.WEBP_MAX_SIDE
    assert _open(result.full).size == (result.width, result.height)


# --- Purge of unused uploads ---


@pytest.fixture
def ready_upload(fake_r2):
    def ready_upload(*, hours_old=25, **fields) -> MediaUpload:
        upload = MediaUpload.objects.create(
            owner=UserFactory(),
            kind=fields.pop("kind", MediaUpload.Kind.POST),
            status=MediaUpload.Status.READY,
            content_type="image/png",
            **fields,
        )
        upload.result_key, upload.thumb_key = f"{upload.id.hex}.webp", f"{upload.id.hex}_t.webp"
        upload.save()
        created_at = timezone.now() - timedelta(hours=hours_old)
        MediaUpload.objects.filter(pk=upload.pk).update(created_at=created_at)
        for key in (upload.result_key, upload.thumb_key):
            fake_r2.objects[key] = b"webp"
        return upload

    return ready_upload


@pytest.mark.django_db
def test_purge_discards_only_old_unclaimed_post_uploads(
    ready_upload, fake_r2, django_capture_on_commit_callbacks
):
    unused = ready_upload()
    kept = [
        ready_upload(hours_old=23),
        ready_upload(claimed_at=timezone.now()),
        ready_upload(kind=MediaUpload.Kind.BANNER),
    ]
    with django_capture_on_commit_callbacks(execute=True):
        purge_discarded_banners_task()

    unused.refresh_from_db()
    assert (unused.status, unused.result_key, unused.thumb_key) == ("discarded", "", "")
    assert set(fake_r2.objects) == {key for u in kept for key in (u.result_key, u.thumb_key)}
    assert all(MediaUpload.objects.get(pk=u.pk).status == "ready" for u in kept)


@pytest.mark.django_db
def test_purge_retries_when_only_the_thumbnail_delete_failed(
    ready_upload, fake_r2, monkeypatch, django_capture_on_commit_callbacks
):
    upload = ready_upload()

    def thumb_delete_fails(key, **kwargs):
        if key == upload.thumb_key:
            raise EndpointConnectionError(endpoint_url="https://r2.test")
        fake_r2.delete(key)

    with monkeypatch.context() as patch:
        patch.setattr(storage, "delete", thumb_delete_fails)
        with django_capture_on_commit_callbacks(execute=True):
            purge_discarded_banners_task()
    assert set(fake_r2.objects) == {upload.thumb_key}

    purge_discarded_banners_task()
    assert fake_r2.objects == {}
    upload.refresh_from_db()
    assert (upload.result_key, upload.thumb_key) == ("", "")


@pytest.mark.django_db
@pytest.mark.parametrize("status", ["pending", "processing"])
def test_the_hourly_job_ends_abandoned_uploads_and_deletes_the_original(
    user_client, fake_r2, status
):
    old, recent = (MediaUpload.objects.get(pk=_start(user_client).json()["id"]) for _ in "ab")
    for upload in (old, recent):
        fake_r2.objects[upload.source_key] = b"original"
    MediaUpload.objects.update(status=status)
    long_ago = timezone.now() - services.ABANDONED_AFTER - timedelta(seconds=1)
    MediaUpload.objects.filter(pk=old.pk).update(created_at=long_ago, updated_at=long_ago)
    purge_discarded_banners_task()
    assert set(fake_r2.objects) == {recent.source_key}
    states = dict(MediaUpload.objects.values_list("pk", "status"))
    assert states == {old.pk: "failed", recent.pk: status}


@pytest.mark.django_db
def test_an_original_that_could_not_be_deleted_is_retried(user_client, fake_r2, monkeypatch):
    def down(*args, **kwargs):
        raise EndpointConnectionError(endpoint_url="https://r2.test")

    upload = _processing(user_client, fake_r2)
    with monkeypatch.context() as outage:
        outage.setattr(storage, "delete", down)
        services.process_post_upload(upload.pk)
    upload.refresh_from_db()
    assert upload.status == "ready" and upload.source_key in fake_r2.objects
    purge_discarded_banners_task()
    assert set(fake_r2.objects) == {upload.result_key, upload.thumb_key}  # still in use
    upload.refresh_from_db()
    assert upload.source_key == ""
