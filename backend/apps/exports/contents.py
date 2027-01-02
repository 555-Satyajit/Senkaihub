"""What is in somebody's copy of their data, and what is left out on purpose.

Every link from a model to a user is either in a section or in LEFT_OUT. A test walks all models
and fails when one is in neither, so whoever adds a model has to decide.

Only what this person wrote, chose or did. Of others at most the username, and only where the
person sees it on the website too. Never what others wrote, who reported them, or what moderators
noted about them.
"""

from collections.abc import Callable
from dataclasses import dataclass

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.db.models import QuerySet

from apps.chat.models import ChatMessage, ChatMessageReport
from apps.clans.models import (
    Clan,
    ClanApplication,
    ClanEvent,
    ClanInvite,
    ClanMembership,
)
from apps.media.models import MediaUpload
from apps.moderation.models import ClanReport, MemberReport, Report
from apps.notifications.models import (
    Notification,
    NotificationChoice,
    PopupSettings,
    PushSubscription,
)
from apps.posts.models import (
    CommentSoulShard,
    HallOfFameEntry,
    PollVote,
    Post,
    PostBookmark,
    PostComment,
    SoulShard,
)
from apps.tracker.models import UserProgress
from apps.users.models import ArtistLink, Block, Follow, FollowRequest, User
from apps.users.visibility import not_hidden_q
from apps.wars.models import War, WarEntry, WarVote

# Columns of the account itself.
ACCOUNT_FIELDS = (
    "username",
    "email",
    "display_name",
    "bio",
    "date_of_birth",
    "avatar_url",
    "banner_url",
    "is_private",
    "is_verified_artist",
    "shards_earned",
    "terms_version",
    "terms_accepted_at",
    "date_joined",
    "onboarded_at",
    "last_login",
    "last_active_at",
)
ACCOUNT_FIELDS_LEFT_OUT = {
    "id": "our own number for the account",
    "session_version": "a counter that signs the person out everywhere",
    "password": "a secret, and unused: everybody signs in with Google",
    "first_name": "never filled in",
    "last_name": "never filled in",
    "is_superuser": "staff only",
    "is_staff": "staff only",
    "is_active": "an account that is locked can't ask for a copy",
    "deletion_requested_at": "neither can one that waits to be erased",
    "trust_level": "moderation",
    "trust_level_updated_at": "moderation",
    "apex_banned_until": "moderation",
    "reports_upheld": "moderation",
    "reports_rejected": "moderation",
}


def _rows(rows: QuerySet, *same: str, **renamed: str) -> list[dict]:
    """One dict per row: the columns in `same` by their own name, the others under a clearer one."""
    names = [*same, *renamed]
    values = rows.order_by("pk").values_list(*same, *renamed.values())
    return [dict(zip(names, row, strict=True)) for row in values.iterator()]


def _account(user: User) -> dict:
    return {
        **{name: getattr(user, name) for name in ACCOUNT_FIELDS},
        "emails": _rows(EmailAddress.objects.filter(user=user), "email", "verified"),
        "sign_ins": _rows(
            SocialAccount.objects.filter(user=user),
            "provider",
            "date_joined",
            "last_login",
            account_id="uid",
            received_from_provider="extra_data",
        ),
        "artist_links": _rows(
            ArtistLink.objects.filter(user=user),
            "platform",
            "profile_url",
            "handle",
            "status",
            "created_at",
        ),
    }


def _posts(user: User) -> list[dict]:
    posts = Post.objects.filter(author=user).select_related("category", "clan", "image_upload")
    posts = posts.prefetch_related("poll_options", "proofs").order_by("pk")
    return [
        {
            "public_id": post.public_id,
            "title": post.title,
            "caption": post.caption,
            "category": post.category.name if post.category else None,
            "audience": post.audience,
            "clan": post.clan.slug if post.clan else None,
            "image": image_path(post.image_upload) if post.image_upload else None,
            "image_url": post.image_url,
            "provenance": post.provenance,
            "source_url": post.source_url,
            "is_spoiler": post.is_spoiler,
            "unlocks_at_unit": post.unlock_unit,
            "include_in_gallery": post.include_in_gallery,
            "poll_options": [option.text for option in post.poll_options.all()],
            "notes_to_prove_it_is_original": [p.note for p in post.proofs.all() if p.note],
            "likes_count": post.likes_count,
            "comments_count": post.comments_count,
            "views_count": post.views_count,
            "created_at": post.created_at,
            "updated_at": post.updated_at,
        }
        for post in posts.iterator(chunk_size=500)
    ]


def _people(user: User, rows: QuerySet, field: str) -> list[dict]:
    """Names of others, without those who are hidden from this person now."""
    return _rows(
        rows.filter(not_hidden_q(user, field)), "created_at", username=f"{field}__username"
    )


def _settings(user: User) -> dict:
    return {
        "notifications": _rows(NotificationChoice.objects.filter(user=user), "group", "choice"),
        "popups": _rows(
            PopupSettings.objects.filter(user=user),
            "is_paused",
            "paused_until",
            "has_quiet_hours",
            "quiet_start",
            "quiet_end",
            "time_zone",
            "hides_details",
        ),
        # Without the address and the keys, with which anybody could send popups to it.
        "popup_devices": _rows(PushSubscription.objects.filter(user=user), "created_at"),
    }


def _clans(user: User) -> dict:
    return {
        "member_of": _rows(
            ClanMembership.objects.filter(user=user), "role", "joined_at", clan="clan__slug"
        ),
        "created": _rows(Clan.objects.filter(created_by=user), "slug", "name", "created_at"),
        "applications": _rows(
            ClanApplication.objects.filter(user=user),
            "message",
            "status",
            "created_at",
            clan="clan__slug",
        ),
        "invites_received": _rows(
            ClanInvite.objects.filter(invitee=user), "created_at", clan="clan__slug"
        ),
        "invites_sent": _rows(
            ClanInvite.objects.filter(created_by=user),
            "created_at",
            "expires_at",
            clan="clan__slug",
        ),
        "what_you_did": _rows(
            ClanEvent.objects.filter(actor=user), "kind", "created_at", clan="clan__slug"
        ),
    }


def _clan_wars(user: User) -> dict:
    return {
        "entries": _rows(
            # Without the slot: until the war is published only those who choose the lineup know it.
            WarEntry.objects.filter(artist=user),
            "created_at",
            war="war__number",
            season="war__season__number",
            clan="clan__slug",
            post="post__public_id",
        ),
        "lineups": _rows(
            WarEntry.objects.filter(
                artist=user, slot__isnull=False, war__status=War.Status.PUBLISHED
            ),
            "slot",
            post="post__public_id",
        ),
        "votes": _rows(
            WarVote.objects.filter(voter=user),
            "choice",
            "created_at",
            war="duel__match__war__number",
            season="duel__match__war__season__number",
            duel="duel__slot",
        ),
    }


def _reports_made(user: User) -> dict:
    """What the person wrote, never what was decided or the text of whom they reported."""
    wrote = ("reason", "note", "created_at")
    return {
        "posts": _rows(Report.objects.filter(reporter=user), *wrote),
        "clans": _rows(ClanReport.objects.filter(reporter=user), *wrote),
        "people_and_comments": _rows(MemberReport.objects.filter(reporter=user), "about", *wrote),
        "messages": _rows(ChatMessageReport.objects.filter(reporter=user), "reason", "created_at"),
    }


def own_images(user: User) -> QuerySet[MediaUpload]:
    ready = MediaUpload.objects.filter(owner=user, status=MediaUpload.Status.READY)
    return ready.exclude(result_key="").order_by("created_at", "pk")


def image_path(upload: MediaUpload) -> str:
    """Where the ZIP has it."""
    return f"images/{upload.kind}-{upload.pk}.webp"


@dataclass(frozen=True)
class Section:
    read: Callable[[User], object]
    # The links to a user that it covers, as "app.Model.field".
    links: tuple[str, ...]


SECTIONS: dict[str, Section] = {
    "account": Section(
        _account,
        ("account.EmailAddress.user", "socialaccount.SocialAccount.user", "users.ArtistLink.user"),
    ),  # fmt: skip
    "posts": Section(_posts, ("posts.Post.author",)),
    "comments": Section(
        lambda user: _rows(
            PostComment.objects.filter(author=user),
            "content",
            "is_deleted",
            "created_at",
            "edited_at",
            post="post__public_id",
        ),
        ("posts.PostComment.author",),
    ),
    "messages": Section(
        lambda user: _rows(
            ChatMessage.objects.filter(author=user),
            "body",
            "created_at",
            "deleted_at",
            clan="room__clan__slug",
            room="room__name",
        ),
        ("chat.ChatMessage.author",),
    ),
    "following": Section(
        lambda user: _people(user, Follow.objects.filter(follower=user), "following"),
        ("users.Follow.follower",),
    ),
    "followers": Section(
        lambda user: _people(user, Follow.objects.filter(following=user), "follower"),
        ("users.Follow.following",),
    ),
    "follow_requests_sent": Section(
        lambda user: _people(user, FollowRequest.objects.filter(sender=user), "target"),
        ("users.FollowRequest.sender",),
    ),
    "follow_requests_received": Section(
        lambda user: _people(user, FollowRequest.objects.filter(target=user), "sender"),
        ("users.FollowRequest.target",),
    ),
    "blocked_accounts": Section(
        # Whom they blocked is hidden from them, but they see these names in Settings.
        lambda user: _people(None, Block.objects.filter(blocker=user), "blocked"),
        ("users.Block.blocker",),
    ),
    "saved_posts": Section(
        lambda user: _rows(
            PostBookmark.objects.filter(user=user), "created_at", post="post__public_id"
        ),
        ("posts.PostBookmark.user",),
    ),
    "soul_shards_given": Section(
        lambda user: {
            "posts": _rows(
                SoulShard.objects.filter(user=user), "created_at", post="post__public_id"
            ),
            "comments": _rows(
                CommentSoulShard.objects.filter(user=user),
                "created_at",
                post="comment__post__public_id",
            ),
        },
        ("posts.SoulShard.user", "posts.CommentSoulShard.user"),
    ),
    "poll_votes": Section(
        lambda user: _rows(
            PollVote.objects.filter(user=user),
            "created_at",
            post="post__public_id",
            option_number="option__order",
        ),
        ("posts.PollVote.user",),
    ),
    "progress": Section(
        lambda user: _rows(
            UserProgress.objects.filter(user=user),
            "unit",
            "source",
            "updated_at",
            series="series__title",
            kind="series__kind",
        ),
        ("tracker.UserProgress.user",),
    ),
    "settings": Section(
        _settings,
        (
            "notifications.NotificationChoice.user",
            "notifications.PopupSettings.user",
            "notifications.PushSubscription.user",
        ),
    ),
    "notifications": Section(
        # Not whom they are about.
        lambda user: _rows(
            Notification.objects.filter(recipient=user), "kind", "created_at", "read_at"
        ),
        ("notifications.Notification.recipient",),
    ),
    "clans": Section(
        _clans,
        (
            "clans.ClanMembership.user",
            "clans.Clan.created_by",
            "clans.ClanApplication.user",
            "clans.ClanInvite.invitee",
            "clans.ClanInvite.created_by",
            "clans.ClanEvent.actor",
        ),
    ),
    "clan_wars": Section(_clan_wars, ("wars.WarEntry.artist", "wars.WarVote.voter")),
    "hall_of_fame": Section(
        lambda user: _rows(
            HallOfFameEntry.objects.filter(author=user), "period_type", "period_key", "rank"
        ),
        ("posts.HallOfFameEntry.author",),
    ),
    "reports_made": Section(
        _reports_made,
        (
            "moderation.Report.reporter",
            "moderation.ClanReport.reporter",
            "moderation.MemberReport.reporter",
            "chat.ChatMessageReport.reporter",
        ),
    ),
    "images": Section(
        lambda user: [
            {"file": image_path(upload), "kind": upload.kind, "uploaded_at": upload.created_at}
            for upload in own_images(user)
        ],
        ("media.MediaUpload.owner",),
    ),
}

_STAFF = "what somebody did as staff belongs to the site"
_MODERATION = "moderation: it would say what was reported, or by whom"
_CLANS = "belongs to the clan; what the person did is under clans"

LEFT_OUT: dict[str, str] = {
    "exports.DataExport.user": "the copy itself",
    "users.User_groups.user": _STAFF,
    "users.User_user_permissions.user": _STAFF,
    "admin.LogEntry.user": _STAFF,
    "users.ArtistLink.verified_by": _STAFF,
    "posts.OriginalProof.reviewed_by": _STAFF,
    "posts.HallOfFameEntry.curated_by": _STAFF,
    "moderation.IntegritySignal.created_by": _STAFF,
    "moderation.IntegritySignal.resolved_by": _STAFF,
    "moderation.ClanReport.resolved_by": _STAFF,
    "moderation.MemberReport.resolved_by": _STAFF,
    "moderation.Strike.issued_by": _STAFF,
    "moderation.Strike.revoked_by": _STAFF,
    "chat.ChatMessage.deleted_by": _STAFF,
    "chat.ChatMessageReport.resolved_by": _STAFF,
    "wars.WarVote.voided_by": _STAFF,
    "moderation.IntegritySignal.subject_user": _MODERATION,
    "moderation.MemberReport.person": _MODERATION,
    "moderation.Strike.user": _MODERATION,
    "users.Block.blocked": "nobody is told who blocked them",
    "notifications.Notification.actor": "it is in somebody else's bell",
    "clans.ClanApplication.decided_by": "somebody else's application",
    "clans.ClanBan.user": "a note of the clan's officers, which the website doesn't show them",
    "clans.ClanBan.banned_by": "about somebody else",
    "clans.ClanEvent.target": "what somebody else did",
    "clans.ClanVault.created_by": _CLANS,
    "chat.ChatRoom.created_by": _CLANS,
    "wars.WarRegistration.registered_by": _CLANS,
    "chat.ChatReadState.user": "only how far they have read, to count unread messages",
}


def read_everything(user: User) -> dict:
    return {name: section.read(user) for name, section in SECTIONS.items()}
