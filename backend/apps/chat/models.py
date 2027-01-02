from django.conf import settings
from django.db import models

from apps.clans.models import ClanRole


class ChatRoom(models.Model):
    """A room of a clan. Sending locks this row, so that message ids are committed in order."""

    clan = models.ForeignKey("clans.Clan", on_delete=models.CASCADE, related_name="chat_rooms")
    name = models.CharField(max_length=30)
    description = models.CharField(max_length=160, blank=True)
    # This role or a higher one may enter.
    min_role = models.CharField(max_length=20, choices=ClanRole, default=ClanRole.MEMBER)
    is_main = models.BooleanField(default=False)  # always open to everyone in the clan
    archived_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clan"], condition=models.Q(is_main=True), name="chat_room_one_main"
            ),
            models.UniqueConstraint(
                fields=["clan", "name"],
                condition=models.Q(archived_at__isnull=True),
                name="chat_room_open_name_unique",
            ),
        ]

    def __str__(self) -> str:
        return f"#{self.name} of {self.clan_id}"


class ChatMessage(models.Model):
    """What somebody said. Deleting hides the text; a daily task erases it later."""

    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_messages"
    )
    body = models.CharField(max_length=1000, blank=True)  # empty once erased
    reply_to = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Chosen by the sender's browser and kept when it tries again.
    client_id = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["author", "client_id"], name="chat_message_sent_once"),
        ]
        indexes = [models.Index(fields=["room", "-id"], name="chat_message_room_idx")]

    def __str__(self) -> str:
        return f"Message {self.pk} in {self.room_id}"


class ChatReadState(models.Model):
    """How far somebody has read a room."""

    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name="read_states")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_read_states"
    )
    last_read_id = models.BigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["room", "user"], name="chat_read_state_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} read {self.room_id} up to {self.last_read_id}"


class ChatMessageReport(models.Model):
    """One person's report of a message. It keeps the text, whatever happens to the message."""

    class Reason(models.TextChoices):
        HARASSMENT = "harassment", "Harassment"
        OFFENSIVE = "offensive", "Offensive"
        POLITICS_RELIGION = "politics_religion", "Politics or religion"
        SPAM = "spam", "Spam"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CONFIRMED = "confirmed", "Confirmed"
        DISMISSED = "dismissed", "Dismissed"

    message = models.ForeignKey(
        ChatMessage, on_delete=models.SET_NULL, null=True, blank=True, related_name="reports"
    )
    # Null once their account is erased.
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="chat_reports_made",
    )
    reason = models.CharField(max_length=20, choices=Reason)
    body_snapshot = models.CharField(max_length=1000)
    status = models.CharField(max_length=10, choices=Status, default=Status.OPEN)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "message"],
                condition=models.Q(status="open"),
                name="chat_report_one_open",
            ),
        ]
        indexes = [models.Index(fields=["reporter", "created_at"], name="chat_report_quota_idx")]

    def __str__(self) -> str:
        return f"{self.reason} report #{self.pk} on message {self.message_id}"
