from datetime import time

from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Something one person should know about. Written by services.notify only."""

    class Kind(models.TextChoices):
        FOLLOW = "follow", "Follow"
        FOLLOW_REQUEST = "follow_request", "Follow request"
        COMMENT = "comment", "Comment"
        REPLY = "reply", "Reply"
        CLAN_APPLICATION = "clan_application", "Clan application"
        CLAN_ACCEPTED = "clan_accepted", "Clan application accepted"
        CLAN_REJECTED = "clan_rejected", "Clan application rejected"
        CLAN_INVITED = "clan_invited", "Invited to a clan"
        CLAN_ROLE_CHANGED = "clan_role_changed", "Clan role changed"
        CLAN_KICKED = "clan_kicked", "Removed from a clan"
        CLAN_LEADER_CHANGED = "clan_leader_changed", "Clan leader changed"
        CLAN_DISBANDED = "clan_disbanded", "Clan disbanded"
        WAR_MATCHED = "war_matched", "Clan war matched"
        WAR_CANCELLED = "war_cancelled", "Clan war cancelled"
        WAR_RESULT = "war_result", "Clan war result"
        REPORT_DECIDED = "report_decided", "Report decided"
        CONTENT_REMOVED = "content_removed", "Content removed"
        EXPORT_READY = "export_ready", "Data download ready"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=30, choices=Kind)
    # What it is about. Deleting any of these deletes the notification, so none is ever broken.
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="+",
    )
    clan = models.ForeignKey(
        "clans.Clan", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    post = models.ForeignKey(
        "posts.Post", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    data = models.JSONField(default=dict, blank=True)
    # A second notification with the same key for the same person is dropped.
    dedupe_key = models.CharField(max_length=100, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "dedupe_key"],
                condition=~models.Q(dedupe_key=""),
                name="notifications_dedupe_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["recipient", "-created_at"], name="notifications_recipient_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.kind} for {self.recipient_id}"


class NotificationChoice(models.Model):
    """What somebody chose for one group. Without a row the group's default holds (groups.py)."""

    class Group(models.TextChoices):
        COMMENTS = "comments", "Comments and replies"
        FOLLOWERS = "followers", "Followers"
        CLAN_REQUESTS = "clan_requests", "Clan invites and applications"
        CLAN_CHANGES = "clan_changes", "Important clan changes"
        CLAN_WARS = "clan_wars", "Clan wars"

    class Choice(models.TextChoices):
        POPUP = "popup", "Bell and popup"
        BELL = "bell", "Bell only"
        OFF = "off", "Off"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_choices"
    )
    group = models.CharField(max_length=20, choices=Group)
    choice = models.CharField(max_length=10, choices=Choice)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "group"], name="notifications_choice_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.group}: {self.choice} for {self.user_id}"


class PopupSettings(models.Model):
    """When somebody's popups may appear, on all their devices. Without a row, the defaults."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="popup_settings"
    )
    is_paused = models.BooleanField(default=False)
    paused_until = models.DateTimeField(null=True, blank=True)  # null: until turned back on
    has_quiet_hours = models.BooleanField(default=False)
    # On the clock of the time zone below. An end before the start is on the next day.
    quiet_start = models.TimeField(default=time(23))
    quiet_end = models.TimeField(default=time(7))
    time_zone = models.CharField(max_length=64, default="UTC")
    hides_details = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "popup settings"

    def __str__(self) -> str:
        return f"Popup settings of {self.user_id}"


class PushSubscription(models.Model):
    """A browser that shows its user's notifications as popups. Written by push_devices only."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_subscriptions"
    )
    # The browser's address at its push service, and the keys that encrypt what is sent there.
    endpoint = models.CharField(max_length=2000, unique=True)
    p256dh = models.CharField(max_length=100)
    auth = models.CharField(max_length=50)
    # Which sign-in it was saved in, so that signing out removes it. Never the session key itself.
    session_hash = models.CharField(max_length=64, db_index=True)
    # Popups end with that sign-in: nothing is sent once it has expired.
    session_expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Push device {self.pk} of {self.user_id}"
