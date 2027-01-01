"""Saving and removing push devices: whose they are, and which addresses are accepted."""

import pytest
from django.contrib.sessions.models import Session
from django.test import Client

from apps.flags.models import FeatureFlag
from apps.notifications.models import PushSubscription
from apps.notifications.push_devices import is_push_address
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
URL = "/api/notifications/push"
ENDPOINT = "https://fcm.googleapis.com/fcm/send/abc"
KEYS = {"p256dh": "B" + "A" * 86, "auth": "A" * 22}


@pytest.fixture(autouse=True)
def _keys(settings):
    settings.VAPID_PUBLIC_KEY = "the-public-key"
    settings.VAPID_PRIVATE_KEY = "the-private-key"
    settings.VAPID_SUBJECT = "mailto:push@example.com"


def _client(user) -> Client:
    client = Client()
    client.force_login(user)
    return client


def _save(client, endpoint=ENDPOINT, **fields):
    body = {"endpoint": endpoint, **KEYS, **fields}
    return client.post(f"{URL}/devices", body, content_type="application/json")


def _remove(client, endpoint=ENDPOINT):
    return client.post(
        f"{URL}/devices/remove", {"endpoint": endpoint}, content_type="application/json"
    )


def _flag_off():
    FeatureFlag.objects.update_or_create(key="notifications.push", defaults={"is_enabled": False})


def test_signed_out_is_401():
    assert Client().get(URL).status_code == 401
    assert _save(Client()).status_code == 401
    assert _remove(Client()).status_code == 401


def test_config_has_the_public_key_only():
    response = _client(UserFactory()).get(URL)
    assert response.json() == {"is_available": True, "public_key": "the-public-key"}


@pytest.mark.parametrize("name", ["VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY", "VAPID_SUBJECT"])
def test_off_without_any_of_the_keys(settings, name):
    setattr(settings, name, "")
    client = _client(UserFactory())
    assert client.get(URL).json() == {"is_available": False, "public_key": ""}
    assert _save(client).json()["code"] == "push_unavailable"


def test_flag_off_still_allows_removing():
    client = _client(UserFactory())
    _save(client)
    _flag_off()
    assert client.get(URL).json()["is_available"] is False
    assert _save(client).json()["code"] == "FEATURE_DISABLED"
    assert _remove(client).status_code == 204
    assert not PushSubscription.objects.exists()


def test_saving_twice_keeps_one_row_and_takes_the_new_session():
    user = UserFactory()
    first, second = _client(user), _client(user)
    assert _save(first).status_code == 204
    _save(second, auth="B" * 21 + "A")
    device = PushSubscription.objects.get()
    assert device.auth.startswith("B")
    assert second.session.session_key not in device.session_hash
    session = Session.objects.get(session_key=second.session.session_key)
    assert device.session_expires_at == session.expire_date
    second.post("/api/users/logout")
    assert not PushSubscription.objects.exists()


def test_device_moves_to_whoever_saves_it_last():
    old, new = UserFactory(), UserFactory()
    _save(_client(old))
    _save(_client(new))
    assert PushSubscription.objects.get().user == new


def test_others_devices_cant_be_removed():
    _save(_client(UserFactory()))
    assert _remove(_client(UserFactory())).status_code == 204
    assert PushSubscription.objects.count() == 1


def test_signing_out_removes_this_device_only():
    user = UserFactory()
    here, elsewhere = _client(user), _client(user)
    _save(here, f"{ENDPOINT}1")
    _save(elsewhere, f"{ENDPOINT}2")
    here.post("/api/users/logout")
    assert PushSubscription.objects.get().endpoint == f"{ENDPOINT}2"


def test_oldest_device_makes_room(settings):
    settings.PUSH_MAX_DEVICES_PER_USER = 2
    client = _client(UserFactory())
    for number in range(3):
        _save(client, f"{ENDPOINT}{number}")
    kept = PushSubscription.objects.values_list("endpoint", flat=True)
    assert set(kept) == {f"{ENDPOINT}1", f"{ENDPOINT}2"}


@pytest.mark.parametrize(
    "endpoint",
    [
        ENDPOINT,
        "https://updates.push.services.mozilla.com/wpush/v2/abc",
        "https://web.push.apple.com/abc",
        "https://wns2-par02p.notify.windows.com/w/?token=a%2bb",
    ],
)
def test_known_push_services_are_accepted(endpoint):
    assert is_push_address(endpoint)


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://fcm.googleapis.com/fcm/send/abc",
        "https://example.com/abc",
        "https://fcm.googleapis.com.evil.com/abc",
        "https://evilpush.apple.com/abc",
        "https://push.apple.com.evil.com/abc",
        "https://evil.com/fcm.googleapis.com",
        "https://fcm.googleapis.com@evil.com/abc",
        "https://evil.com\\@fcm.googleapis.com/abc",
        "https://fcm.googleapis.com:8443/abc",
        "https://fcm.googleapis.com:port/abc",
        "https://127.0.0.1/abc",
        "https://[::1]/abc",
        "https://fcm.googleapis.com/a b",
        "not a url",
        "",
    ],
)
def test_other_addresses_are_refused(endpoint):
    response = _save(_client(UserFactory()), endpoint)
    assert response.json()["code"] == "invalid_push_address"
    assert not PushSubscription.objects.exists()


@pytest.mark.parametrize("keys", [{"p256dh": "AAAA"}, {"auth": "AAAA"}, {"auth": "not base64!"}])
def test_broken_keys_are_refused(keys):
    assert _save(_client(UserFactory()), **keys).json()["code"] == "invalid_push_keys"


def test_saving_is_rate_limited():
    client = _client(UserFactory())
    assert {_save(client).status_code for _ in range(31)} == {204, 429}
