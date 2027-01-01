"""Ending the open streams of people who lost the right to them.

A stream checks who is asking only while it opens. All of the person's streams are closed: a browser
that is still signed in connects again by itself.
"""

from apps.realtime.publisher import publish_access_changed


def close_on_sign_out(sender, user, **kwargs) -> None:
    """Django sends this before it deletes the session, so sign out inside a transaction."""
    if user is not None:
        publish_access_changed([user.pk])


def close_on_deactivation(sender, instance, created, update_fields, **kwargs) -> None:
    """Any save that leaves the account inactive. Without open streams it does nothing."""
    if created or (update_fields is not None and "is_active" not in update_fields):
        return
    if not instance.is_active:
        publish_access_changed([instance.pk])
