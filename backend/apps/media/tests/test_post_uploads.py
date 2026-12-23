"""Tests for post image uploads: presigned PUT, scanners, and Celery processing."""

from datetime import timedelta

import pytest
from django.conf import settings
from django.utils import timezone

from apps.media import services
from apps.media.models import MediaUpload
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
