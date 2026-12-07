from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    """Custom user so profile fields can be added later without a painful migration."""

    avatar_url = models.CharField(max_length=255, blank=True)
    display_name = models.CharField(max_length=50, blank=True)
    bio = models.CharField(max_length=300, blank=True)
    banner_url = models.CharField(max_length=500, blank=True)
    is_private = models.BooleanField(default=False)
    shards_earned = models.PositiveIntegerField(default=0)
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


class Follow(models.Model):
    follower = models.ForeignKey(User, on_delete=models.CASCADE, related_name="following_relations")
    following = models.ForeignKey(User, on_delete=models.CASCADE, related_name="follower_relations")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["follower", "following"], name="users_follow_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.follower_id} -> {self.following_id}"
