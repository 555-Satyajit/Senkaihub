"""Asking for a copy, downloading it, and its end."""

from datetime import timedelta

import pytest
from botocore.exceptions import EndpointConnectionError
from celery.exceptions import Retry
from django.test import Client
from django.utils import timezone

from apps.exports import services, tasks
from apps.exports.models import DataExport
from apps.media import storage
from apps.notifications.models import Notification
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

URL = "/api/exports/"


def _client(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


def _ask(client) -> tuple[int, str | None]:
    response = client.post(URL)
    return response.status_code, response.json().get("code")


@pytest.fixture
def bucket(settings, fake_r2):
    settings.R2_PRIVATE_BUCKET = "private-test"
    return fake_r2


@pytest.fixture
def queued(monkeypatch):
    """The ids of the exports that a worker would build now."""
    ids = []
    monkeypatch.setattr(tasks.build_export_task, "delay", ids.append)
    return ids


@pytest.fixture
def ask(queued, django_capture_on_commit_callbacks):
    def ask(client):
        with django_capture_on_commit_callbacks(execute=True):
            return _ask(client)

    return ask


@pytest.fixture
def build(queued, django_capture_on_commit_callbacks):
    def build():
        with django_capture_on_commit_callbacks(execute=True):
            services.build_export(queued.pop())

    return build


def _age(**fields):
    DataExport.objects.update(**fields)


def _broken(*args, **kwargs):
    raise EndpointConnectionError(endpoint_url="https://r2.test")


def test_from_asking_to_downloading(bucket, ask, build):
    user = UserFactory()
    client = _client(user)
    assert client.get(f"{URL}latest").json() is None
    assert ask(client) == (201, None)
    assert client.get(f"{URL}latest").json()["status"] == "pending"
    assert ask(client) == (409, "export_in_progress")

    build()
    latest = client.get(f"{URL}latest").json()
    assert latest["status"] == "ready"
    [(key, content)] = bucket.private.items()
    assert latest["file"]["size"] == len(content)
    assert bucket.objects == {}  # never the public one
    assert user.username not in key
    link = client.get(f"{URL}{latest['file']['id']}/link")
    assert link.json()["url"] == f"https://r2.test/private/{key}?expires=300"
    assert link["Cache-Control"] == "no-store"
    [told] = client.get("/api/notifications/").json()["items"]
    assert told["kind"] == "export_ready"


def test_only_its_owner_can_reach_it(bucket, ask, build):
    owner = _client(UserFactory())
    ask(owner)
    build()
    export = owner.get(f"{URL}latest").json()
    stranger = _client(UserFactory(is_staff=True, is_superuser=True))
    assert stranger.get(f"{URL}latest").json() is None
    assert stranger.get(f"{URL}{export['file']['id']}/link").status_code == 404
    assert Client().get(f"{URL}{export['file']['id']}/link").status_code == 401
    assert Client().post(URL).status_code == 401


def test_one_a_day(bucket, ask, build):
    client = _client(UserFactory())
    ask(client)
    build()
    first = client.get(f"{URL}latest").json()
    assert ask(client) == (429, "export_too_soon")
    _age(created_at=timezone.now() - timedelta(hours=25))
    assert ask(client) == (201, None)
    build()
    # Only the newest can still be downloaded.
    assert client.get(f"{URL}{first['file']['id']}/link").status_code == 404
    assert client.get(f"{URL}latest").json()["file"]["id"] != first["file"]["id"]
    assert ask(_client(UserFactory())) == (201, None)


def test_an_earlier_file_stays_available_until_the_new_one_is_ready(bucket, ask, build):
    client = _client(UserFactory())
    ask(client)
    build()
    file = client.get(f"{URL}latest").json()["file"]
    _age(created_at=timezone.now() - timedelta(hours=25))
    ask(client)
    pending = client.get(f"{URL}latest").json()
    assert (pending["status"], pending["file"]) == ("pending", file)
    services.fail_export(DataExport.objects.get(status="pending").pk)
    failed = client.get(f"{URL}latest").json()
    assert (failed["status"], failed["file"]) == ("failed", file)
    assert client.get(f"{URL}{file['id']}/link").status_code == 200


@pytest.mark.parametrize("name", ["", "public"])
def test_without_a_private_bucket_it_fails_clearly(settings, fake_r2, ask, queued, name):
    settings.R2_BUCKET_NAME, settings.R2_PRIVATE_BUCKET = "public", name
    assert ask(_client(UserFactory())) == (503, "export_unavailable")
    assert not DataExport.objects.exists()
    assert queued == []


def test_a_failed_one_can_be_tried_again(bucket, ask, build, queued, monkeypatch):
    client = _client(UserFactory())
    ask(client)
    with monkeypatch.context() as patch:
        patch.setattr(storage, "upload", _broken)
        export_id = queued.pop()
        with pytest.raises(Retry):
            tasks.build_export_task.apply(args=[export_id], throw=True)
        assert client.get(f"{URL}latest").json()["status"] == "pending"
        with pytest.raises(EndpointConnectionError):
            tasks.build_export_task.apply(args=[export_id], throw=True, retries=tasks.MAX_RETRIES)
    latest = client.get(f"{URL}latest").json()
    assert (latest["status"], latest["next_request_at"]) == ("failed", None)
    assert not Notification.objects.exists()
    assert ask(client) == (201, None)
    build()
    assert client.get(f"{URL}latest").json()["status"] == "ready"


def test_when_nothing_can_be_queued_it_fails_at_once(bucket, ask, monkeypatch):
    def unreachable(*args):
        raise ConnectionError

    monkeypatch.setattr(tasks.build_export_task, "delay", unreachable)
    client = _client(UserFactory())
    assert ask(client) == (201, None)
    assert client.get(f"{URL}latest").json()["status"] == "failed"


def test_building_twice_makes_one(bucket, ask, build, queued):
    ask(_client(UserFactory()))
    [export_id] = queued
    build()
    services.build_export(export_id)
    assert len(bucket.private) == 1
    assert Notification.objects.count() == 1


def test_it_is_deleted_after_7_days(bucket, ask, build, monkeypatch):
    client = _client(UserFactory())
    ask(client)
    build()
    export = DataExport.objects.get()
    assert export.expires_at - timezone.now() > timedelta(days=6, hours=23)
    services.purge_exports()
    assert len(bucket.private) == 1

    _age(expires_at=timezone.now())
    assert client.get(f"{URL}latest").json() is None
    assert client.get(f"{URL}{export.pk}/link").status_code == 404
    with monkeypatch.context() as patch:
        patch.setattr(storage, "delete", _broken)
        services.purge_exports()
    assert DataExport.objects.exists()  # still known, so that it is tried again
    services.purge_exports()
    assert bucket.private == {}
    assert not DataExport.objects.exists()


def test_nothing_is_left_of_it_once_the_account_is_gone(bucket, ask, build, queued):
    ready, building = UserFactory(), UserFactory()
    ask(_client(ready))
    build()
    ask(_client(building))
    ready.delete()
    services.purge_exports()
    assert bucket.private == {}
    # Erased while a worker writes the file: it is not built, or not kept.
    building.delete()
    services.build_export(queued.pop())
    _age(created_at=timezone.now() - timedelta(days=2))
    services.purge_exports()
    assert bucket.private == {}
    assert not DataExport.objects.exists()


def test_an_account_erased_while_the_file_is_written(bucket, ask, queued, monkeypatch):
    user = UserFactory()
    ask(_client(user))
    upload = storage.upload

    def erase_then_upload(*args, **kwargs):
        upload(*args, **kwargs)
        user.delete()

    monkeypatch.setattr(storage, "upload", erase_then_upload)
    services.build_export(queued.pop())
    assert len(bucket.private) == 1
    _age(created_at=timezone.now() - timedelta(days=2))
    services.purge_exports()
    assert bucket.private == {}


def test_one_that_a_worker_lost_can_be_asked_for_again(bucket, ask):
    client = _client(UserFactory())
    ask(client)
    _age(created_at=timezone.now() - timedelta(hours=3))
    services.purge_exports()
    assert client.get(f"{URL}latest").json()["status"] == "failed"
    assert ask(client) == (201, None)
