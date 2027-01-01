"""Series and how far people are in them.

Imports nothing from apps.posts or apps.clans: the rule for who sees a post reads UserProgress.
"""

from django.conf import settings
from django.db import models

TITLE_MAX = 200


class SeriesKind(models.TextChoices):
    ANIME = "anime", "Anime"  # counted in episodes
    MANGA = "manga", "Manga"  # counted in chapters


class Series(models.Model):
    """One anime or manga. Most come from Wikidata (import_wikidata_series), some from admins."""

    # Not unique: a remake can share its title with the original.
    title = models.CharField(max_length=TITLE_MAX)
    title_native = models.CharField(max_length=TITLE_MAX, blank=True)
    kind = models.CharField(max_length=10, choices=SeriesKind)
    # Episodes or chapters. Null when unknown or still running.
    total_units = models.PositiveIntegerField(null=True, blank=True)
    # Only a confirmed total limits progress: an imported one is a hint that goes out of date.
    total_confirmed = models.BooleanField(default=False)
    wikidata_id = models.CharField(max_length=20, null=True, blank=True, unique=True)
    # An admin edited it, so the import leaves it alone.
    is_curated = models.BooleanField(default=False)
    # Inactive series aren't offered any more. Vaults and progress that exist keep working.
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "series"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(total_confirmed=False) | models.Q(total_units__isnull=False),
                name="ck_series_confirmed_has_total",
                violation_error_message="Enter the total before confirming it.",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.kind})"


class SeriesExternalId(models.Model):
    """A series' id on another site. One series can cover several entries there."""

    class Provider(models.TextChoices):
        MAL = "mal", "MyAnimeList"
        ANILIST = "anilist", "AniList"

    series = models.ForeignKey(Series, on_delete=models.CASCADE, related_name="external_ids")
    # Both sites number anime and manga separately.
    kind = models.CharField(max_length=10, choices=SeriesKind)
    provider = models.CharField(max_length=10, choices=Provider)
    external_id = models.CharField(max_length=20)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "kind", "external_id"], name="tracker_external_id_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.provider} {self.kind} {self.external_id}"


class UserProgress(models.Model):
    """How far someone says they are in a series. Private: no endpoint shows it to others."""

    class Source(models.TextChoices):
        SELF = "self", "Entered by hand"
        FILE = "file", "List file"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="series_progress"
    )
    series = models.ForeignKey(Series, on_delete=models.CASCADE, related_name="progress")
    # The last episode or chapter finished; 0 means not started.
    unit = models.PositiveIntegerField(default=0)
    source = models.CharField(max_length=10, choices=Source, default=Source.SELF)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "series"], name="tracker_progress_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} at {self.unit} of {self.series_id}"
