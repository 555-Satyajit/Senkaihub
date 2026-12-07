from datetime import timedelta

import pytest
from botocore.exceptions import EndpointConnectionError
from django.utils import timezone

from apps.media import services, storage
from apps.media.models import MediaUpload
from apps.media.tasks import MAX_RETRIES, process_banner_upload_task
from apps.media.tests.images import image_bytes
from apps.users.tests.factories import UserFactory

URL = "/api/media/banner-uploads"


class RetryScheduled(Exception):
    pass


def _start(client, size=1000, content_type="image/jpeg"):
    return client.post(
        URL, {"content_type": content_type, "size": size}, content_type="application/json"
    )


@pytest.fixture
def user_client(client):
    user = UserFactory()
    client.force_login(user)
    client.user = user
    return client


def _upload_and_confirm(client, fake_r2, data, capture):
    res = _start(client, size=len(data))
    assert res.status_code == 201
    upload_id = res.json()["id"]
    upload = MediaUpload.objects.get(pk=upload_id)
    fake_r2.objects[upload.source_key] = data  # what the browser's PUT would store
    with capture(execute=True):
        res = client.post(f"{URL}/{upload_id}/confirm")
    assert res.status_code == 202
    return upload_id, upload.source_key


@pytest.mark.django_db
def test_start_returns_presigned_url_for_pending_upload(user_client, fake_r2):
    res = _start(user_client, size=1234, content_type="image/webp")
    assert res.status_code == 201
    body = res.json()
    upload = MediaUpload.objects.get(pk=body["id"])
    assert upload.status == MediaUpload.Status.PENDING
    assert upload.source_key.startswith(f"uploads/banners/{user_client.user.id}/")
    assert upload.source_key in body["upload_url"] and "length=1234" in body["upload_url"]
    assert body["headers"] == {"Content-Type": "image/webp"}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("content_type", "size", "code"),
    [("image/gif", 100, "unsupported_type"), ("image/jpeg", 11 * 1024 * 1024, "file_too_large")],
)
def test_start_rejects_bad_files(user_client, fake_r2, content_type, size, code):
    res = _start(user_client, size=size, content_type=content_type)
    assert res.status_code == 400
    assert res.json()["code"] == code


@pytest.mark.django_db
def test_start_is_rate_limited(user_client, fake_r2):
    for _ in range(services.UPLOADS_PER_HOUR):
        assert _start(user_client).status_code == 201
    res = _start(user_client)
    assert res.status_code == 429
    assert res.json()["code"] == "too_many_uploads"


@pytest.mark.django_db
def test_start_requires_login(client, fake_r2):
    assert _start(client).status_code == 401


@pytest.mark.django_db
def test_full_flow_produces_webp_and_removes_original(
    user_client, fake_r2, django_capture_on_commit_callbacks
):
    upload_id, source_key = _upload_and_confirm(
        user_client, fake_r2, image_bytes((2400, 800)), django_capture_on_commit_callbacks
    )
    body = user_client.get(f"{URL}/{upload_id}").json()
    assert body["status"] == "ready"
    result_key = (
        f"banners/{user_client.user.id}/{MediaUpload.objects.get(pk=upload_id).id.hex}.webp"
    )
    assert body["banner_url"] == f"https://media.test/{result_key}"
    assert fake_r2.objects[result_key][:4] == b"RIFF"
    assert fake_r2.meta[result_key]["content_type"] == "image/webp"
    assert "immutable" in fake_r2.meta[result_key]["cache_control"]
    assert source_key not in fake_r2.objects


@pytest.mark.django_db
def test_invalid_image_fails_with_message(user_client, fake_r2, django_capture_on_commit_callbacks):
    upload_id, source_key = _upload_and_confirm(
        user_client, fake_r2, b"not an image", django_capture_on_commit_callbacks
    )
    body = user_client.get(f"{URL}/{upload_id}").json()
    assert body["status"] == "failed"
    assert body["error_code"] == "invalid_image"
    assert body["error_message"]
    assert body["banner_url"] is None
    assert source_key not in fake_r2.objects


@pytest.mark.django_db
def test_confirm_without_put_fails_as_missing(
    user_client, fake_r2, django_capture_on_commit_callbacks
):
    upload_id = _start(user_client).json()["id"]
    with django_capture_on_commit_callbacks(execute=True):
        user_client.post(f"{URL}/{upload_id}/confirm")
    assert user_client.get(f"{URL}/{upload_id}").json()["error_code"] == "upload_missing"


@pytest.mark.django_db
def test_confirm_twice_queues_processing_once(
    user_client, fake_r2, django_capture_on_commit_callbacks
):
    upload_id = _start(user_client).json()["id"]
    with django_capture_on_commit_callbacks() as callbacks:
        user_client.post(f"{URL}/{upload_id}/confirm")
        user_client.post(f"{URL}/{upload_id}/confirm")
    assert len(callbacks) == 1


@pytest.mark.django_db
def test_other_users_upload_is_not_found(user_client, client, fake_r2):
    upload_id = _start(user_client).json()["id"]
    client.force_login(UserFactory())
    assert client.get(f"{URL}/{upload_id}").status_code == 404
    assert client.post(f"{URL}/{upload_id}/confirm").status_code == 404


@pytest.mark.django_db
def test_stuck_processing_upload_times_out(user_client, fake_r2):
    upload_id = _start(user_client).json()["id"]
    MediaUpload.objects.filter(pk=upload_id).update(
        status=MediaUpload.Status.PROCESSING,
        updated_at=timezone.now() - services.PROCESSING_TIMEOUT - timedelta(seconds=1),
    )
    body = user_client.get(f"{URL}/{upload_id}").json()
    assert (body["status"], body["error_code"]) == ("failed", "timed_out")


@pytest.mark.django_db
def test_fresh_pending_upload_stays_pending(user_client, fake_r2):
    upload_id = _start(user_client).json()["id"]
    assert user_client.get(f"{URL}/{upload_id}").json()["status"] == "pending"


@pytest.mark.django_db
def test_expired_pending_upload_times_out_and_removes_original(user_client, fake_r2):
    upload_id = _start(user_client).json()["id"]
    upload = MediaUpload.objects.get(pk=upload_id)
    fake_r2.objects[upload.source_key] = b"never confirmed"
    MediaUpload.objects.filter(pk=upload_id).update(
        created_at=timezone.now() - services.PENDING_TIMEOUT - timedelta(seconds=1)
    )
    body = user_client.get(f"{URL}/{upload_id}").json()
    assert (body["status"], body["error_code"]) == ("failed", "timed_out")
    assert upload.source_key not in fake_r2.objects


@pytest.mark.django_db
def test_failed_dispatch_can_be_confirmed_again(
    user_client, fake_r2, monkeypatch, django_capture_on_commit_callbacks
):
    def broker_down(*args, **kwargs):
        raise ConnectionError("broker unreachable")

    upload_id = _start(user_client).json()["id"]
    with monkeypatch.context() as m, django_capture_on_commit_callbacks(execute=True):
        m.setattr(process_banner_upload_task, "delay", broker_down)
        user_client.post(f"{URL}/{upload_id}/confirm")
    assert MediaUpload.objects.get(pk=upload_id).status == MediaUpload.Status.PENDING

    with django_capture_on_commit_callbacks() as callbacks:
        user_client.post(f"{URL}/{upload_id}/confirm")
    assert len(callbacks) == 1


@pytest.mark.django_db
def test_second_delivery_keeps_the_ready_banner(user_client, fake_r2, monkeypatch):
    upload_id = _start(user_client).json()["id"]
    upload = MediaUpload.objects.get(pk=upload_id)
    fake_r2.objects[upload.source_key] = image_bytes()
    MediaUpload.objects.filter(pk=upload_id).update(status=MediaUpload.Status.PROCESSING)

    real_upload = fake_r2.upload

    def other_delivery_finishes_first(key, *args, **kwargs):
        real_upload(key, *args, **kwargs)
        MediaUpload.objects.filter(pk=upload_id).update(
            status=MediaUpload.Status.READY, result_key=key
        )

    monkeypatch.setattr(storage, "upload", other_delivery_finishes_first)
    services.process_banner_upload(upload_id)
    upload.refresh_from_db()
    assert upload.status == MediaUpload.Status.READY
    assert upload.result_key in fake_r2.objects


@pytest.mark.django_db
def test_failed_banner_delete_is_retried(user_client, fake_r2, monkeypatch):
    upload = MediaUpload.objects.create(
        owner=user_client.user,
        kind=MediaUpload.Kind.BANNER,
        status=MediaUpload.Status.READY,
        content_type="image/webp",
        source_key="uploads/x",
        result_key=f"banners/{user_client.user.id}/unsaved.webp",
    )
    fake_r2.objects[upload.result_key] = b"webp"

    def down(key):
        raise EndpointConnectionError(endpoint_url="https://r2.test")

    with monkeypatch.context() as m:
        m.setattr(storage, "delete", down)
        services.discard_unused_banners(user_client.user)
    upload.refresh_from_db()
    assert upload.status == MediaUpload.Status.DISCARDED
    assert upload.result_key in fake_r2.objects  # still owed a delete

    services.purge_discarded_banners()
    assert f"banners/{user_client.user.id}/unsaved.webp" not in fake_r2.objects
    upload.refresh_from_db()
    assert upload.result_key == ""


@pytest.mark.django_db
def test_storage_outage_retries_then_fails(user_client, fake_r2, monkeypatch):
    def down(*args, **kwargs):
        raise EndpointConnectionError(endpoint_url="https://r2.test")

    def retry(exc, countdown):
        raise RetryScheduled(countdown)

    monkeypatch.setattr(storage, "download", down)
    monkeypatch.setattr(process_banner_upload_task, "retry", retry)
    upload_id = _start(user_client).json()["id"]
    MediaUpload.objects.filter(pk=upload_id).update(status=MediaUpload.Status.PROCESSING)

    # Attempts left: the task asks Celery to retry with backoff.
    process_banner_upload_task.push_request(retries=1)
    try:
        with pytest.raises(RetryScheduled) as scheduled:
            process_banner_upload_task.run(upload_id)
    finally:
        process_banner_upload_task.pop_request()
    assert scheduled.value.args == (2,)
    assert MediaUpload.objects.get(pk=upload_id).status == MediaUpload.Status.PROCESSING

    # Out of attempts: the upload fails instead of hanging in "processing".
    process_banner_upload_task.push_request(retries=MAX_RETRIES)
    try:
        process_banner_upload_task.run(upload_id)
    finally:
        process_banner_upload_task.pop_request()
    assert user_client.get(f"{URL}/{upload_id}").json()["error_code"] == "processing_error"


@pytest.mark.django_db
def test_late_finish_after_timeout_deletes_result(user_client, fake_r2, monkeypatch):
    upload_id = _start(user_client).json()["id"]
    upload = MediaUpload.objects.get(pk=upload_id)
    fake_r2.objects[upload.source_key] = image_bytes()
    MediaUpload.objects.filter(pk=upload_id).update(status=MediaUpload.Status.PROCESSING)

    real_upload = fake_r2.upload

    def upload_then_time_out(key, *args, **kwargs):
        real_upload(key, *args, **kwargs)
        services.fail_upload(upload_id, "timed_out")

    monkeypatch.setattr(storage, "upload", upload_then_time_out)
    services.process_banner_upload(upload_id)
    assert MediaUpload.objects.get(pk=upload_id).status == MediaUpload.Status.FAILED
    assert not any(k.startswith("banners/") for k in fake_r2.objects)
