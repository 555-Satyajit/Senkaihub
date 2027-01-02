from django.conf import settings
from django.db import models
from django.db.models.functions import Lower, Upper
from django.utils import timezone


class ClanRole(models.TextChoices):
    LEADER = "leader", "Leader"
    CO_LEADER = "co_leader", "Co-leader"
    OFFICER = "officer", "Officer"
    MEMBER = "member", "Member"


class ClanFocus(models.Model):
    """What a clan is about. Written by admins."""

    name = models.CharField(max_length=40, unique=True)
    # Never changes after creation: it is in the addresses of filtered directories.
    slug = models.SlugField(max_length=40, unique=True)
    # Clans keep a tag that is switched off, but nobody can choose it any more.
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "clan focuses"

    def __str__(self) -> str:
        return self.name


class Clan(models.Model):
    """A crew of fans. Services that change its members or role counts lock this row first."""

    class JoinPolicy(models.TextChoices):
        OPEN = "open", "Open"
        APPROVAL = "approval", "Approval"
        INVITE = "invite", "Invite only"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"  # hidden from outsiders, read-only for members
        DISBANDED = "disbanded", "Disbanded"

    name = models.CharField(max_length=40)
    # The slug and tag never change after creation.
    slug = models.CharField(max_length=60)
    tag = models.CharField(max_length=5)  # stored uppercase
    motto = models.CharField(max_length=160, blank=True)
    description = models.CharField(max_length=1000, blank=True)
    focus = models.ForeignKey(ClanFocus, on_delete=models.PROTECT, related_name="clans")
    join_policy = models.CharField(max_length=20, choices=JoinPolicy, default=JoinPolicy.APPROVAL)
    status = models.CharField(max_length=20, choices=Status, default=Status.ACTIVE)
    # Optional custom title per role key. Cosmetic: permissions.py decides what a role can do.
    role_titles = models.JSONField(default=dict, blank=True)
    crest_url = models.CharField(max_length=500, blank=True)
    banner_url = models.CharField(max_length=500, blank=True)
    # The uploads behind those URLs, so their files can be deleted when they are replaced.
    crest_upload = models.ForeignKey(
        "media.MediaUpload", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    banner_upload = models.ForeignKey(
        "media.MediaUpload", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    member_count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="clans_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    disbanded_at = models.DateTimeField(null=True, blank=True)
    # Set once a disbanded clan's name, slug and tag are free for others to use again.
    names_released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                condition=models.Q(names_released_at__isnull=True),
                name="clans_clan_name_ci_unique",
            ),
            models.UniqueConstraint(
                fields=["slug"],
                condition=models.Q(names_released_at__isnull=True),
                name="clans_clan_slug_unique",
            ),
            models.UniqueConstraint(
                Upper("tag"),
                condition=models.Q(names_released_at__isnull=True),
                name="clans_clan_tag_ci_unique",
            ),
        ]
        # The directory's two sort orders; it lists active clans only.
        indexes = [
            models.Index(
                fields=["-created_at", "-id"],
                condition=models.Q(status="active"),
                name="clans_clan_newest_idx",
            ),
            models.Index(
                fields=["-member_count", "-id"],
                condition=models.Q(status="active"),
                name="clans_clan_members_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} [{self.tag}]"


class ClanMembership(models.Model):
    """Who is in a clan right now. Leaving deletes the row; the history is in ClanEvent."""

    clan = models.ForeignKey(Clan, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="clan_memberships"
    )
    role = models.CharField(max_length=20, choices=ClanRole, default=ClanRole.MEMBER)
    joined_at = models.DateTimeField(auto_now_add=True)
    # Can't send chat messages until then. Goes with the row, so joining again clears it.
    muted_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user"], name="clans_membership_one_clan_per_user"),
            models.UniqueConstraint(
                fields=["clan"],
                condition=models.Q(role="leader"),
                name="clans_membership_one_leader",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} in {self.clan_id} ({self.role})"


class ClanApplication(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    clan = models.ForeignKey(Clan, on_delete=models.CASCADE, related_name="applications")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="clan_applications"
    )
    message = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=20, choices=Status, default=Status.PENDING)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clan", "user"],
                condition=models.Q(status="pending"),
                name="clans_application_one_pending",
            ),
        ]
        indexes = [
            models.Index(
                fields=["clan", "status", "created_at"], name="clans_application_queue_idx"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} -> {self.clan_id} ({self.status})"


class ClanInvite(models.Model):
    """A way into the clan past its join policy: for one person, or for anyone with the link."""

    clan = models.ForeignKey(Clan, on_delete=models.CASCADE, related_name="invites")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    # Empty for a link that anyone can use.
    invitee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="clan_invites",
    )
    code = models.CharField(max_length=32, unique=True)
    expires_at = models.DateTimeField()
    max_uses = models.PositiveSmallIntegerField(default=1)
    uses = models.PositiveSmallIntegerField(default=0)
    # Withdrawn by an officer, declined, or pointless because the person joined or was banned.
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clan", "invitee"],
                condition=models.Q(invitee__isnull=False, revoked_at__isnull=True, uses=0),
                name="clans_invite_one_open_per_invitee",
            ),
        ]

    def __str__(self) -> str:
        return f"Invite {self.pk} to {self.clan_id}"

    @property
    def is_open(self) -> bool:
        """The same rule as selectors.open_invites."""
        return (
            self.revoked_at is None
            and self.uses < self.max_uses
            and self.expires_at > timezone.now()
        )


class ClanBan(models.Model):
    clan = models.ForeignKey(Clan, on_delete=models.CASCADE, related_name="bans")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="clan_bans"
    )
    banned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["clan", "user"], name="clans_ban_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} banned from {self.clan_id}"


class ClanVault(models.Model):
    """A clan's discussion of one series. Its posts open one by one, as a member gets further
    (posts.selectors._visibility_q)."""

    clan = models.ForeignKey(Clan, on_delete=models.CASCADE, related_name="vaults")
    # Deleting a vault deletes its posts, so a series can't take its vaults with it.
    series = models.ForeignKey("tracker.Series", on_delete=models.PROTECT, related_name="vaults")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    # Closed for good: the posts stay, and only their authors see them.
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["clan", "series"],
                condition=models.Q(archived_at__isnull=True),
                name="clans_vault_one_open_per_series",
            ),
        ]

    def __str__(self) -> str:
        return f"Vault {self.pk} of {self.clan_id}"


class ClanEvent(models.Model):
    """The clan's history. Written by events.record_event, never edited."""

    class Kind(models.TextChoices):
        CREATED = "created", "Created"
        UPDATED = "updated", "Updated"
        JOINED = "joined", "Joined"
        LEFT = "left", "Left"
        KICKED = "kicked", "Kicked"
        BANNED = "banned", "Banned"
        UNBANNED = "unbanned", "Unbanned"
        ROLE_CHANGED = "role_changed", "Role changed"
        LEADER_CHANGED = "leader_changed", "Leader changed"
        APPLICATION_ACCEPTED = "application_accepted", "Application accepted"
        APPLICATION_REJECTED = "application_rejected", "Application rejected"
        DISBANDED = "disbanded", "Disbanded"
        POST_PINNED = "post_pinned", "Post pinned"
        POST_UNPINNED = "post_unpinned", "Post unpinned"
        POST_REMOVED = "post_removed", "Post removed"
        SUSPENDED = "suspended", "Suspended"
        UNSUSPENDED = "unsuspended", "Unsuspended"
        NAME_RESET = "name_reset", "Name reset"
        IMAGES_CLEARED = "images_cleared", "Images cleared"
        INVITE_CREATED = "invite_created", "Invite created"
        INVITE_REVOKED = "invite_revoked", "Invite revoked"

    clan = models.ForeignKey(Clan, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    target = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    kind = models.CharField(max_length=30, choices=Kind)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["clan", "-created_at"], name="clans_event_clan_idx")]

    def __str__(self) -> str:
        return f"{self.kind} in {self.clan_id}"
