"""The browsers that get a person's notifications as popups."""

import base64
import binascii
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sessions.models import Session
from django.db import transaction
from django.utils.crypto import salted_hmac

from apps.flags.services import is_feature_enabled
from apps.notifications.models import PushSubscription
from common.errors import RuleViolation

# The push services of Chrome, Firefox, Safari and Edge, as their own docs name them. Our server
# calls these addresses, so anything else would let a user make it call any URL.
# https://developer.chrome.com/blog/web-push-interop-wins
# https://mozilla-services.github.io/autopush-rs/
PUSH_HOSTS = {"fcm.googleapis.com", "updates.push.services.mozilla.com"}
# Any host below these:
# https://webkit.org/blog/12945/meet-web-push/
# https://learn.microsoft.com/windows/apps/develop/notifications/push-notifications/firewall-allowlist-config
PUSH_DOMAINS = ("push.apple.com", "notify.windows.com")

# What a URL may consist of. Parsers disagree about the rest, such as a backslash.
_URL_CHARACTERS = re.compile(r"[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+")


def is_push_on() -> bool:
    """Both flags are on and every key is set. A flag without a row counts as on."""
    keys = (settings.VAPID_PUBLIC_KEY, settings.VAPID_PRIVATE_KEY, settings.VAPID_SUBJECT)
    flags = ("notifications", "notifications.push")
    return all(keys) and all(is_feature_enabled(flag) for flag in flags)


def push_config() -> dict:
    is_available = is_push_on()
    return {
        "is_available": is_available,
        "public_key": settings.VAPID_PUBLIC_KEY if is_available else "",
    }


def save_device(user, *, session_key: str, endpoint: str, p256dh: str, auth: str) -> None:
    """Add this browser, or update it. One that somebody else used becomes this user's alone."""
    if not is_push_on():
        raise RuleViolation("push_unavailable", "Push notifications aren't available right now.")
    if not is_push_address(endpoint):
        raise RuleViolation(
            "invalid_push_address", "This browser's push service isn't supported.", field="endpoint"
        )
    # An uncompressed P-256 point and a 16-byte secret, as the Push API defines them.
    if _decoded_size(p256dh) != 65 or _decoded_size(auth) != 16:
        raise RuleViolation("invalid_push_keys", "These aren't valid push keys.")
    # The stored one: a request's own session only says when it would expire if it were saved now.
    session = Session.objects.filter(session_key=session_key).first()
    if session is None:  # signed out in another tab at this very moment
        raise RuleViolation("not_authenticated", "Sign in first.", status=401)
    with transaction.atomic():
        PushSubscription.objects.update_or_create(
            endpoint=endpoint,
            defaults={
                "user": user,
                "p256dh": p256dh,
                "auth": auth,
                "session_hash": hash_session_key(session_key),
                "session_expires_at": session.expire_date,
            },
        )
        newest = PushSubscription.objects.filter(user=user).order_by("-updated_at", "-pk")
        too_many = list(newest.values_list("pk", flat=True)[settings.PUSH_MAX_DEVICES_PER_USER :])
        PushSubscription.objects.filter(pk__in=too_many).delete()


def remove_device(user, endpoint: str) -> None:
    PushSubscription.objects.filter(user=user, endpoint=endpoint).delete()


def remove_session_devices(session_key: str) -> None:
    PushSubscription.objects.filter(session_hash=hash_session_key(session_key)).delete()


def hash_session_key(session_key: str) -> str:
    return salted_hmac("apps.notifications.push", session_key, algorithm="sha256").hexdigest()


def is_push_address(endpoint: str) -> bool:
    """HTTPS, on a known push service, with nothing that could lead anywhere else."""
    if not _URL_CHARACTERS.fullmatch(endpoint):
        return False
    try:
        url = urlsplit(endpoint)
        port = url.port
    except ValueError:
        return False
    if url.scheme != "https" or "@" in url.netloc or port not in (None, 443):
        return False
    host = url.hostname or ""
    return host in PUSH_HOSTS or host.endswith(tuple(f".{domain}" for domain in PUSH_DOMAINS))


def _decoded_size(value: str) -> int | None:
    try:
        padded = value + "=" * (-len(value) % 4)
        return len(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, ValueError):
        return None
