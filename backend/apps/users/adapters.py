"""allauth hooks. Google is the only way in, so local (email/password) signup stays closed."""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.moderation import kept_records


class AccountAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        return False


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def is_open_for_signup(self, request, sociallogin):
        return True

    def pre_social_login(self, request, sociallogin):
        # Otherwise the sign-in page could only say that something went wrong.
        # A locked account stays locked out after it was erased.
        account = sociallogin.account
        if (
            not sociallogin.user.is_active
            if sociallogin.is_existing
            else kept_records.is_locked_out(account.provider, account.uid)
        ):
            raise ValidationError("This account is locked.", code="account_locked")
        erased_from = sociallogin.user.erased_from if sociallogin.is_existing else None
        if erased_from is not None and timezone.now() >= erased_from:
            raise ValidationError("This account was deleted.", code="account_deleted")

    def save_user(self, request, sociallogin, form=None):
        with transaction.atomic():
            user = super().save_user(request, sociallogin, form)
            account = sociallogin.account
            kept_records.restore_record(user, account.provider, account.uid)
        return user
