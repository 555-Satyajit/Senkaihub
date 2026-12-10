from django.core.validators import RegexValidator
from django.db import models

flag_key_validator = RegexValidator(
    regex=r"^[a-z0-9_.]+$",
    message="Flag key must contain only lowercase letters, numbers, underscores, and dots.",
)


class FeatureFlag(models.Model):
    """Hierarchical feature flag controllable from Django Admin."""

    key = models.CharField(
        max_length=100,
        unique=True,
        validators=[flag_key_validator],
        help_text="Dot-separated key, e.g. 'clans' or 'clans.wars'.",
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children",
    )
    is_enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["key"]

    def __str__(self) -> str:
        status = "ON" if self.is_enabled else "OFF"
        return f"{self.key} ({status})"

    @property
    def effective_enabled(self) -> bool:
        """Return True only if this flag and all ancestors are enabled."""
        if not self.is_enabled:
            return False
        if self.parent is not None:
            return self.parent.effective_enabled
        return True
