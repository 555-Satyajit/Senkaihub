from django.conf import settings
from django.db import models


class WarSeason(models.Model):
    """Eight weeks of wars, with one table of points."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        FINISHED = "finished", "Finished"

    number = models.PositiveIntegerField(unique=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status, default=Status.ACTIVE)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(
                fields=["status"],
                condition=models.Q(status="active"),
                name="wars_season_one_active",
            ),
        ]

    def __str__(self) -> str:
        return f"Season {self.number}"


class WarTheme(models.Model):
    """What a war's drawings are about. Written by admins."""

    title = models.CharField(max_length=80, unique=True)
    description = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)
    # The admins' choice for the next war. Without one it is the least recently used theme.
    is_next = models.BooleanField(default=False, editable=False)
    last_used_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["title"]
        constraints = [
            models.UniqueConstraint(
                fields=["is_next"], condition=models.Q(is_next=True), name="wars_theme_one_next"
            ),
        ]

    def __str__(self) -> str:
        return self.title


class War(models.Model):
    """One week's contest. Only schedule.advance_wars and the admin actions move it on."""

    class Status(models.TextChoices):
        REGISTRATION = "registration", "Registration"
        SUBMISSION = "submission", "Submission"
        VOTING = "voting", "Voting"
        REVIEW = "review", "Review"
        PUBLISHED = "published", "Published"
        CANCELLED = "cancelled", "Cancelled"

    season = models.ForeignKey(WarSeason, on_delete=models.PROTECT, related_name="wars")
    number = models.PositiveSmallIntegerField()  # the week of the season, from 1
    theme = models.ForeignKey(WarTheme, on_delete=models.PROTECT, related_name="wars")
    status = models.CharField(max_length=12, choices=Status, default=Status.REGISTRATION)
    # Registration opens here. Unique, so however many workers try, a week has one war.
    starts_at = models.DateTimeField(unique=True)
    registration_closes_at = models.DateTimeField()
    submissions_close_at = models.DateTimeField()
    voting_closes_at = models.DateTimeField()
    results_at = models.DateTimeField()

    class Meta:
        ordering = ["-starts_at"]
        constraints = [
            models.UniqueConstraint(fields=["season", "number"], name="wars_war_number_unique"),
        ]

    def __str__(self) -> str:
        return f"Season {self.season_id}, war {self.number}"


# Nothing moves these any more.
FINAL_STATUSES = (War.Status.PUBLISHED, War.Status.CANCELLED)


class WarRegistration(models.Model):
    war = models.ForeignKey(War, on_delete=models.CASCADE, related_name="registrations")
    clan = models.ForeignKey(
        "clans.Clan", on_delete=models.CASCADE, related_name="war_registrations"
    )
    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["war", "clan"], name="wars_registration_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.clan_id} in war {self.war_id}"


class WarMatch(models.Model):
    class Result(models.TextChoices):
        PENDING = "pending", "Pending"
        A = "a", "Clan A won"
        B = "b", "Clan B won"
        DRAW = "draw", "Draw"
        BYE = "bye", "Bye"

    war = models.ForeignKey(War, on_delete=models.CASCADE, related_name="matches")
    clan_a = models.ForeignKey("clans.Clan", on_delete=models.CASCADE, related_name="+")
    # Null for a bye: an odd number of clans leaves one without an opponent.
    clan_b = models.ForeignKey(
        "clans.Clan", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    # Pending until the war is published.
    result = models.CharField(max_length=10, choices=Result, default=Result.PENDING)
    # Whether that clan had disbanded when the war was published.
    a_gone = models.BooleanField(default=False)
    b_gone = models.BooleanField(default=False)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["war", "clan_a"], name="wars_match_clan_a_unique"),
            models.UniqueConstraint(fields=["war", "clan_b"], name="wars_match_clan_b_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.clan_a_id} against {self.clan_b_id or 'nobody'} in war {self.war_id}"

    @property
    def is_bye(self) -> bool:
        return self.clan_b_id is None
