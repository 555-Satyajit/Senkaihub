"""Ending every sign-in of somebody."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.models import Session

from apps.notifications.models import PushSubscription
from apps.realtime.publisher import publish_access_changed
from apps.users.models import User


def sign_out_everywhere(user: User) -> None:
    """End every session, popup device and open tab. The caller has locked the user.

    It takes the same time however many people are signed in: the sessions are refused from now
    on, and Django deletes each one when it is next used.
    """
    user.session_version += 1
    user.save(update_fields=["session_version"])
    _end_devices_and_tabs(user)


def delete_sessions(user: User) -> None:
    """The same for an account that is about to be erased: nothing of it may stay in a session.

    It reads every session that began after the account did, so only use it for new accounts, or
    outside a request.
    """
    # Sessions don't refer to their user, so each has to be opened. Google's id is in them too.
    signed_in_since = user.date_joined + timedelta(seconds=settings.SESSION_COOKIE_AGE)
    sessions = Session.objects.filter(expire_date__gte=signed_in_since)
    own = [s.pk for s in sessions.iterator() if s.get_decoded().get(SESSION_KEY) == str(user.pk)]
    Session.objects.filter(pk__in=own).delete()
    _end_devices_and_tabs(user)


def _end_devices_and_tabs(user: User) -> None:
    PushSubscription.objects.filter(user=user).delete()
    publish_access_changed([user.pk])
