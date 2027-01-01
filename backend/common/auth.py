"""Who is asking. Nobody can use their account before they have finished signing up.

`onboarded_auth` is for every endpoint that needs an account, reads included. Endpoints that are
open to everybody take their viewer from `viewer_of`. Only signing up and logging out use ninja's
plain `django_auth`.
"""

from django.contrib.auth.models import AnonymousUser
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


def viewer_of(request):
    """Who looks at something public. Somebody who hasn't finished signing up sees what a
    signed-out visitor sees, without what their clan, follows or own posts would add."""
    user = request.user
    return AnonymousUser() if user.is_authenticated and user.needs_onboarding else user
