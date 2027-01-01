"""allauth hooks. Google is the only way in, so local (email/password) signup stays closed."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.core.exceptions import ValidationError


class AccountAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return False


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def is_open_for_signup(self, request, sociallogin):
        return True

    def pre_social_login(self, request, sociallogin):
        # Otherwise the sign-in page could only say that something went wrong.
        if sociallogin.is_existing and not sociallogin.user.is_active:
            raise ValidationError("This account is locked.", code="account_locked")
