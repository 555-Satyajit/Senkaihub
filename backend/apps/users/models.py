from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    """Custom user so profile fields can be added later without a painful migration."""

    avatar_url = models.CharField(max_length=255, blank=True)
    terms_version = models.CharField(max_length=20, blank=True)
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    # Null until the user picks a handle, avatar, and accepts the terms after first sign-in.
    onboarded_at = models.DateTimeField(null=True, blank=True)

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(Lower("username"), name="users_user_username_ci_unique"),
        ]

    @property
    def needs_onboarding(self) -> bool:
        return self.onboarded_at is None
