"""Signing out ends the popups on that browser, so the next person there never gets them."""

from apps.notifications.push_devices import remove_session_devices


def remove_devices_on_sign_out(sender, request, **kwargs) -> None:
    """Django sends this before it deletes the session, so its key can still be read."""
    session = getattr(request, "session", None)
    if session is not None and session.session_key:
        remove_session_devices(session.session_key)
