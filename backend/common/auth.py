"""Session auth for write endpoints: the user must be signed in and have finished onboarding."""

from ninja.security import SessionAuth

from apps.users.activity import touch_last_active
from common.errors import RuleViolation


class OnboardedAuth(SessionAuth):
    """Like `django_auth`, but rejects users who haven't finished signing up.

    That is a username, the Terms and a date of birth, which older accounts may still lack.

    Signed out returns None, so ninja answers 401 as usual.
    """

    def authenticate(self, request, key):
        user = super().authenticate(request, key)
        if user is not None and user.needs_onboarding:
            raise RuleViolation(
                "onboarding_required", "Finish setting up your account first.", status=403
            )
        if user is not None:
            touch_last_active(user)
        return user


onboarded_auth = OnboardedAuth()
