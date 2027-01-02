import uuid

from django.conf import settings
from django.db import models


class DataExport(models.Model):
    """Somebody's copy of their own data: one ZIP in the private bucket, for a few days.

    The row stays until its file is really gone. That is why deleting the person only takes their
    name off it: a cascade would lose the key, and with it the file.
    """

    class Status(models.TextChoices):
        PENDING = "pending"
        READY = "ready"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="data_exports"
    )
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING)
    size = models.PositiveBigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(status="pending"),
                name="exports_one_pending_per_user",
            ),
        ]
        indexes = [models.Index(fields=["user", "-created_at"], name="exports_user_idx")]

    def __str__(self) -> str:
        return f"Export {self.pk} ({self.status})"

    @property
    def key(self) -> str:
        """Names nobody: it may stay in the storage's own logs."""
        return f"exports/{self.pk}.zip"
