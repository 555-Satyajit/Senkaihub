"""Series and how far people are in them.

Imports nothing from apps.posts or apps.clans: the rule for who sees a post reads UserProgress.
"""

from django.conf import settings
from django.db import models

TITLE_MAX = 200


class SeriesKind(models.TextChoices):
    ANIME = "anime", "Anime"  # counted in episodes
    MANGA = "manga", "Manga"  # counted in chapters
    MANHWA = "manhwa", "Manhwa"  # counted in chapters
    MANHUA = "manhua", "Manhua"  # counted in chapters


class SeriesStatus(models.TextChoices):
    AIRING = "airing", "Airing / Ongoing"
    UPCOMING = "upcoming", "Upcoming"
    FINISHED = "finished", "Finished"
    HIATUS = "hiatus", "Hiatus"
    UNKNOWN = "unknown", "Unknown"


class Series(models.Model):
    """One anime, manga, manhwa, or manhua. Synced from Kitsu/Wikidata or curated by admins."""

    # Not unique: a remake can share its title with the original.
    title = models.CharField(max_length=TITLE_MAX)
    title_native = models.CharField(max_length=TITLE_MAX, blank=True)
    kind = models.CharField(max_length=10, choices=SeriesKind)
    subtype = models.CharField(max_length=20, blank=True, default="")
    status = models.CharField(
        max_length=16, choices=SeriesStatus, default=SeriesStatus.UNKNOWN, blank=True
    )
    synopsis = models.TextField(blank=True, default="")
    genres = models.JSONField(default=list, blank=True)
    start_date = models.DateField(null=True, blank=True)
    popularity_rank = models.PositiveIntegerField(null=True, blank=True, db_index=True)
    youtube_trailer_id = models.CharField(max_length=32, blank=True, default="")
    poster_url = models.URLField(max_length=500, blank=True, default="")
    banner_url = models.URLField(max_length=500, blank=True, default="")
    blur_data_url = models.TextField(blank=True, default="")
    accent_color = models.CharField(max_length=7, blank=True, default="")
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
        KITSU = "kitsu", "Kitsu"

    series = models.ForeignKey(Series, on_delete=models.CASCADE, related_name="external_ids")
    # Sites number anime and comics separately.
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


class SeriesRelation(models.Model):
    """Links seasons, prequels, sequels, and adaptations between two Series rows."""

    class Role(models.TextChoices):
        SEQUEL = "sequel", "Sequel"
        PREQUEL = "prequel", "Prequel"
        ADAPTATION = "adaptation", "Adaptation"
        SIDE_STORY = "side_story", "Side story"
        SPINOFF = "spinoff", "Spin-off"
        OTHER = "other", "Related"

    from_series = models.ForeignKey(
        Series, on_delete=models.CASCADE, related_name="outgoing_relations"
    )
    to_series = models.ForeignKey(
        Series, on_delete=models.CASCADE, related_name="incoming_relations"
    )
    role = models.CharField(max_length=20, choices=Role, default=Role.OTHER)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["from_series", "to_series", "role"], name="tracker_series_relation_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.from_series_id} -{self.role}-> {self.to_series_id}"


class KitsuSyncState(models.Model):
    """Tracks the next pagination offset per SeriesKind for daily incremental Kitsu syncs."""

    kind = models.CharField(max_length=10, choices=SeriesKind, unique=True)
    next_offset = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Kitsu {self.kind} @ offset {self.next_offset}"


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
