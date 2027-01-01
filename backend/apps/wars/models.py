import uuid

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
    # When the lineups became final and the duels were made. Voting opens after that, once every
    # image has its anonymous copy.
    lineups_closed_at = models.DateTimeField(null=True, blank=True)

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


class WarEntry(models.Model):
    """One member's drawing for a war. The drawing is a sealed post until the war is over."""

    war = models.ForeignKey(War, on_delete=models.CASCADE, related_name="entries")
    clan = models.ForeignKey("clans.Clan", on_delete=models.CASCADE, related_name="war_entries")
    # Both go null when the account or the post is deleted once the lineups are final. Before
    # that the entry goes as well (withdrawals.py).
    artist = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="war_entries",
    )
    post = models.OneToOneField(
        "posts.Post", on_delete=models.SET_NULL, null=True, blank=True, related_name="war_entry"
    )
    slot = models.PositiveSmallIntegerField(null=True, blank=True)  # its place in the lineup, 1-3
    # The copy that voters see. Nothing about it leads to the artist or the clan.
    blind_image_url = models.URLField(max_length=500, blank=True)
    # Decided when the results are calculated: the drawing didn't count, so its opponent won.
    is_out = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "war entries"
        constraints = [
            models.UniqueConstraint(fields=["war", "artist"], name="wars_entry_one_per_artist"),
            models.UniqueConstraint(
                fields=["war", "clan", "slot"],
                condition=models.Q(slot__isnull=False),
                name="wars_entry_slot_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(slot__isnull=True) | models.Q(slot__gte=1, slot__lte=3),
                name="wars_entry_slot_1_3",
            ),
        ]

    def __str__(self) -> str:
        return f"Entry {self.pk} in war {self.war_id}"


class WarDuel(models.Model):
    """One drawing of each clan, side by side."""

    class Result(models.TextChoices):
        PENDING = "pending", "Pending"
        A = "a", "Entry A won"
        B = "b", "Entry B won"
        DRAW = "draw", "Draw"

    # What voters get. Matches are public, and a counting id would show which one a duel is in.
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    match = models.ForeignKey(WarMatch, on_delete=models.CASCADE, related_name="duels")
    slot = models.PositiveSmallIntegerField()
    # Null when that clan had no drawing for the slot.
    entry_a = models.ForeignKey(
        WarEntry, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    entry_b = models.ForeignKey(
        WarEntry, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    result = models.CharField(max_length=10, choices=Result, default=Result.PENDING)

    class Meta:
        ordering = ["match", "slot"]
        constraints = [
            models.UniqueConstraint(fields=["match", "slot"], name="wars_duel_slot_unique"),
        ]

    def __str__(self) -> str:
        return f"Duel {self.slot} of match {self.match_id}"


class WarVote(models.Model):
    """One person's choice in a duel. Never changed and never deleted, so that nobody votes twice
    and a result can be counted again."""

    class Choice(models.TextChoices):
        A = "a", "Entry A"
        B = "b", "Entry B"

    duel = models.ForeignKey(WarDuel, on_delete=models.CASCADE, related_name="votes")
    # Null after the account is deleted. The vote still counts.
    voter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="war_votes",
    )
    choice = models.CharField(max_length=1, choices=Choice)
    ip_hash = models.CharField(max_length=32, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # An admin found it to be dishonest: it stays, and isn't counted.
    voided_at = models.DateTimeField(null=True, blank=True)
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    void_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["duel", "voter"], name="wars_vote_one_per_voter"),
        ]

    def __str__(self) -> str:
        return f"Vote {self.pk} in duel {self.duel_id}"


class ClanSeasonStanding(models.Model):
    """One clan's row in a season's table. Only standings.rebuild writes it, from match results."""

    season = models.ForeignKey(WarSeason, on_delete=models.CASCADE, related_name="standings")
    clan = models.ForeignKey(
        "clans.Clan", on_delete=models.CASCADE, related_name="season_standings"
    )
    rank = models.PositiveIntegerField()
    vp = models.PositiveIntegerField()
    wins = models.PositiveSmallIntegerField()
    draws = models.PositiveSmallIntegerField()
    losses = models.PositiveSmallIntegerField()
    byes = models.PositiveSmallIntegerField()
    duels_won = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["season", "rank"]
        constraints = [
            models.UniqueConstraint(fields=["season", "clan"], name="wars_standing_clan_unique"),
            models.UniqueConstraint(fields=["season", "rank"], name="wars_standing_rank_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.clan_id}: rank {self.rank} in season {self.season_id}"


class ClanAward(models.Model):
    """A place among the first three of a finished season."""

    clan = models.ForeignKey("clans.Clan", on_delete=models.CASCADE, related_name="war_awards")
    season = models.ForeignKey(WarSeason, on_delete=models.CASCADE, related_name="awards")
    rank = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["season", "rank"]
        constraints = [
            models.UniqueConstraint(fields=["season", "rank"], name="wars_award_rank_unique"),
        ]

    def __str__(self) -> str:
        return f"Rank {self.rank} in season {self.season_id} for clan {self.clan_id}"
