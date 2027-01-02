"""Ending every sign-in of somebody."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.models import Session

from apps.notifications.models import PushSubscription
from apps.realtime.publisher import publish_access_changed
from apps.users.models import User


def end_sessions(user: User) -> None:
    """Sign them out everywhere, with their popups and open tabs."""
    # Sessions don't refer to their user, so each has to be opened. Google's id is in them too.
    signed_in_since = user.date_joined + timedelta(seconds=settings.SESSION_COOKIE_AGE)
    sessions = Session.objects.filter(expire_date__gte=signed_in_since)
    own = [s.pk for s in sessions.iterator() if s.get_decoded().get(SESSION_KEY) == str(user.pk)]
    Session.objects.filter(pk__in=own).delete()
    PushSubscription.objects.filter(user=user).delete()
    publish_access_changed([user.pk])
