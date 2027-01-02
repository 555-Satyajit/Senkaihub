import logging
import re
import uuid
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Count, IntegerField, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.media import selectors as media_selectors
from apps.media import services as media_services
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.users import age, selectors
from apps.users.block_services import lock_pair, user_not_found
from apps.users.models import Follow, User
from apps.users.trust import compute_trust_level
from apps.users.visibility import blocked_by, is_hidden
from common.blocklist import contains_blocked_term
from common.errors import RuleViolation

logger = logging.getLogger(__name__)

TERMS_VERSION = "2026-12-04"
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,24}$")
RESERVED_USERNAMES = frozenset(
    {"admin", "administrator", "senkaihub", "senkai", "moderator", "mod", "staff", "support",
     "system", "root", "official", "help", "security", "null", "undefined", "me", "api"}
)  # fmt: skip
AVATAR_COUNT = 380
AVATAR_RE = re.compile(r"^/avatars/(\d{1,3})\.svg$")
BANNER_COUNT = 8
BANNER_RE = re.compile(r"^/banners/(\d{1,2})\.svg$")
PROFILE_TEXT_FIELDS = ("display_name", "bio")


def username_problem(username: str, *, user: User | None = None) -> str | None:
    """Return why a username cannot be used ("invalid", "not_allowed", "taken"), or None."""
    if not USERNAME_RE.fullmatch(username):
        return "invalid"
    if username.lower() in RESERVED_USERNAMES or contains_blocked_term(username):
        return "not_allowed"
    if selectors.username_taken(username, exclude=user):
        return "taken"
    return None


def _check_avatar(avatar_url: str) -> None:
    match = AVATAR_RE.fullmatch(avatar_url)
    if not match or not 1 <= int(match.group(1)) <= AVATAR_COUNT:
        raise RuleViolation("invalid_avatar", "Pick one of the provided avatars.")


def _check_banner(user: User, banner_url: str) -> None:
    # An empty banner means "use the default".
    if banner_url == "":
        return
    match = BANNER_RE.fullmatch(banner_url)
    if match and 1 <= int(match.group(1)) <= BANNER_COUNT:
        return
    # A banner the user uploaded and we converted; never another user's.
    if media_selectors.ready_banner_for_url(user, banner_url) is not None:
        return
    raise RuleViolation("invalid_banner", "Pick one of the provided banners or upload your own.")


_USERNAME_ERRORS = {
    "invalid": ("invalid_username", "Use 3-24 letters, numbers, or underscores.", 400),
    "not_allowed": ("username_not_allowed", "That username is not allowed.", 400),
    "taken": ("username_taken", "That username is already taken.", 409),
}


class AccountRefused(RuleViolation):
    """Too young. The account is already erased or locked; the caller ends the session."""


def complete_onboarding(
    user: User, *, username: str, avatar_url: str, accept_terms: bool, date_of_birth: date
) -> User:
    """Finish signing up. Raises AccountRefused, with the account erased, for somebody too young."""
    with transaction.atomic():
        _lock(user)
        if user.onboarded_at is not None:
            raise RuleViolation("already_onboarded", "Your profile is already set up.", status=409)
        if not accept_terms:
            raise RuleViolation("terms_not_accepted", "Accept the Terms and Privacy Policy.")
        is_old_enough = _check_date_of_birth(date_of_birth)
        if is_old_enough:
            _save_onboarding(user, username, avatar_url, date_of_birth)
        else:
            _erase_new_account(user)
    if not is_old_enough:
        raise AccountRefused(
            "under_minimum_age",
            f"You must be at least {settings.MINIMUM_AGE} to use SenkaiHub. We didn't create your "
            "account, and we erased your email address, your name and the link to Google.",
            status=403,
        )
    return user


def add_date_of_birth(user: User, date_of_birth: date) -> User:
    """For accounts that finished signing up before we asked. It can be given only once.

    Somebody too young is locked out (AccountRefused). Nothing is erased: they may have content.
    """
    with transaction.atomic():
        _lock(user)
        if user.onboarded_at is None:
            raise RuleViolation("onboarding_required", "Finish setting up your account first.", 403)
        if user.date_of_birth is not None:
            raise RuleViolation(
                "date_of_birth_already_set", "Your date of birth is already saved.", status=409
            )
        is_old_enough = _check_date_of_birth(date_of_birth)
        user.date_of_birth = date_of_birth
        if not is_old_enough:  # never the other way: an admin may have locked it meanwhile
            user.is_active = False
        user.save(update_fields=["date_of_birth", "is_active"])
    if not is_old_enough:
        raise AccountRefused(
            "account_locked",
            f"You must be at least {settings.MINIMUM_AGE} to use SenkaiHub, so we locked your "
            "account.",
            status=403,
        )
    return user


def _lock(user: User) -> None:
    """Read the user again and hold the row, so that two answers at once can't both count."""
    try:
        user.refresh_from_db(from_queryset=User.objects.select_for_update())
    except User.DoesNotExist:  # the other answer has just erased the account
        raise RuleViolation("not_authenticated", "Sign in first.", status=401) from None


def _check_date_of_birth(date_of_birth: date) -> bool:
    """Whether they are old enough. Raises RuleViolation for a date nobody here was born on."""
    today = age.utc_today()
    if not age.is_possible_birthday(date_of_birth, today):
        raise RuleViolation(
            "invalid_date_of_birth", "Enter your real date of birth.", field="date_of_birth"
        )
    return age.is_old_enough(date_of_birth, today)


def _save_onboarding(user: User, username: str, avatar_url: str, date_of_birth: date) -> None:
    if problem := username_problem(username, user=user):
        raise RuleViolation(*_USERNAME_ERRORS[problem])
    _check_avatar(avatar_url)
    now = timezone.now()
    user.username = username
    user.avatar_url = avatar_url
    user.terms_version = TERMS_VERSION
    user.terms_accepted_at = now
    user.onboarded_at = now
    user.date_of_birth = date_of_birth
    try:
        with transaction.atomic():
            user.save(
                update_fields=[
                    "username", "avatar_url", "terms_version", "terms_accepted_at", "onboarded_at",
                    "date_of_birth",
                ]
            )  # fmt: skip
    except IntegrityError:
        # Another account claimed the name between the check and the save.
        raise RuleViolation(*_USERNAME_ERRORS["taken"]) from None


def _erase_new_account(user: User) -> None:
    """Delete an account that never finished signing up. The email and Google link go with it."""
    # Sessions don't refer to their user, and Google's id for the person is in them.
    created_since = user.date_joined + timedelta(seconds=settings.SESSION_COOKIE_AGE)
    sessions = Session.objects.filter(expire_date__gte=created_since)
    own = [s.pk for s in sessions.iterator() if s.get_decoded().get(SESSION_KEY) == str(user.pk)]
    Session.objects.filter(pk__in=own).delete()
    invalidate_profile_on_commit(user.username)  # made from the name or email Google gave us
    User.objects.filter(pk=user.pk).delete()


def update_profile(user: User, **fields) -> User:
    """Apply a partial profile edit. Only keys present in `fields` change."""
    for name in PROFILE_TEXT_FIELDS:
        if name in fields:
            fields[name] = fields[name].strip()
    if fields.get("display_name") and contains_blocked_term(fields["display_name"]):
        raise RuleViolation("display_name_not_allowed", "That display name is not allowed.")
    if "avatar_url" in fields:
        _check_avatar(fields["avatar_url"])
    with transaction.atomic():
        old_banner = user.banner_url
        if "banner_url" in fields:
            # Hold the row lock media cleanup takes, so the upload can't be discarded between
            # the check and the save.
            old_banner = (
                User.objects.select_for_update()
                .values_list("banner_url", flat=True)
                .get(pk=user.pk)
            )
            _check_banner(user, fields["banner_url"])

        for name, value in fields.items():
            setattr(user, name, value)
        if fields:
            user.save(update_fields=list(fields))
            cache.delete(selectors.profile_cache_key(user.username))
        if fields.get("banner_url", old_banner) != old_banner:
            # Delete the replaced uploaded banner's file once the new one is committed.
            transaction.on_commit(lambda: media_services.discard_banner_url(user, old_banner))
    return user


def view_profile(username: str, viewer: User | None) -> dict:
    """A profile as `viewer` may see it. Private profiles are visible to their owner only.

    Whoever blocked them is told so. To the one who was blocked, the other doesn't exist.
    """
    profile = selectors.public_profile(username)
    if profile is None:
        raise user_not_found()
    viewer_id = viewer.id if viewer is not None and viewer.is_authenticated else None
    if is_hidden(viewer, profile["id"]):
        if blocked_by(viewer).filter(pk=profile["id"]).exists():
            raise RuleViolation("blocked_by_you", "You blocked this account.", status=403)
        raise user_not_found()
    if profile["is_private"] and viewer_id != profile["id"]:
        raise RuleViolation("private_profile", "This profile is private.", status=403)

    followers, following = selectors.follow_counts(profile["id"])
    return {
        **profile,
        "followers_count": followers,
        "following_count": following,
        "is_following": bool(viewer_id)
        and viewer_id != profile["id"]
        and selectors.is_following(viewer_id, profile["id"]),
    }


def _follow_target(username: str) -> User:
    target = selectors.user_by_username(username)
    if target is None:
        raise user_not_found()
    return target


def follow(follower: User, username: str) -> None:
    target = _follow_target(username)
    if target.id == follower.id:
        raise RuleViolation("invalid", "Cannot follow yourself.")
    with transaction.atomic():
        lock_pair(follower, target)
        if is_hidden(follower, target.pk):
            raise user_not_found()
        # Follow requests do not exist yet, so private accounts cannot be followed at all.
        if target.is_private:
            raise RuleViolation("private_profile", "This profile is private.", status=403)
        _, is_new = Follow.objects.get_or_create(follower=follower, following=target)
        if not is_new:
            return
        # The key outlives the follow, so following again later doesn't notify again.
        notify(
            [target.pk],
            Notification.Kind.FOLLOW,
            actor=follower,
            dedupe_key=f"follow:{follower.pk}",
        )


def unfollow(follower: User, username: str) -> None:
    target = _follow_target(username)
    if is_hidden(follower, target.pk):
        raise user_not_found()
    Follow.objects.filter(follower=follower, following=target).delete()


def invalidate_profile_on_commit(username: str) -> None:
    """Drop the cached public profile once the current transaction commits."""
    cache_key = selectors.profile_cache_key(username)
    transaction.on_commit(lambda: _invalidate_profile_cache(cache_key))


def _invalidate_profile_cache(cache_key: str) -> None:
    try:
        # The new version comes first: a reader that loaded the user before this write can then
        # no longer store what it read as current.
        cache.set(
            selectors.profile_version_key(cache_key),
            uuid.uuid4().hex,
            timeout=2 * selectors.PROFILE_CACHE_TTL,  # outlives anything cached before it
        )
        cache.delete(cache_key)
    except Exception:
        logger.exception("Failed to invalidate profile cache key %s", cache_key)


def recompute_shards_earned(user_id: int) -> int:
    """Recompute and persist the Soul Shards a user earned, invalidating their profile cache.

    Post shards are the ones that count for The Apex (Post.apex_shards_count: trusted, non-self).
    Comment shards count from everyone but the user.
    """
    from apps.posts.models import CommentSoulShard, Post

    with transaction.atomic():
        username = (
            User.objects.select_for_update()
            .filter(pk=user_id)
            .values_list("username", flat=True)
            .first()
        )
        if username is None:
            return 0

        post_total = (
            Post.objects.filter(author_id=user_id).aggregate(total=Sum("apex_shards_count"))[
                "total"
            ]
            or 0
        )
        comment_total = (
            CommentSoulShard.objects.filter(comment__author_id=user_id, comment__is_deleted=False)
            .exclude(user_id=user_id)
            .count()
        )
        value = post_total + comment_total
        User.objects.filter(pk=user_id).update(shards_earned=value)
        invalidate_profile_on_commit(username)
    return value


TRUST_BATCH_SIZE = 1000


def _count_per_user(rows, user_field: str = "author"):
    """Per-user count of `rows` as an independent subquery (0 when the user has none)."""
    counts = (
        rows.filter(**{user_field: OuterRef("pk")})
        .order_by()
        .values(user_field)
        .annotate(n=Count("pk"))
        .values("n")
    )
    return Coalesce(Subquery(counts, output_field=IntegerField()), 0)


def recompute_trust_levels(users=None, *, now=None, batch_size: int = TRUST_BATCH_SIZE) -> int:
    """Recompute trust levels for `users` (default: everyone). Returns how many changed.

    Activity and strikes are annotated in SQL and rows are walked in primary-key batches, so each
    batch costs one SELECT plus at most one bulk UPDATE, and only users whose level changed are
    written.
    Each batch locks its rows while it reads and writes, so an admin's verification change can't
    be overwritten by a level computed from the old value. The lock is `no_key`, as in
    artist_link_services, which calls this while holding the user's row.
    """
    from apps.moderation.models import Strike
    from apps.posts.models import Post, PostComment

    now = now or timezone.now()
    base = (users if users is not None else User.objects.all()).order_by("pk")
    base = base.annotate(
        activity=_count_per_user(Post.objects)
        + _count_per_user(PostComment.objects.filter(is_deleted=False)),
        active_strikes=_count_per_user(Strike.objects.active(now), "user"),
    ).only(
        "pk",
        "onboarded_at",
        "is_verified_artist",
        "reports_upheld",
        "reports_rejected",
        "trust_level",
    )
    changed_total = 0
    last_pk = 0
    while True:
        with transaction.atomic():
            # no_key: don't block, or deadlock with, inserts that only reference these users.
            rows = base.select_for_update(no_key=True).filter(pk__gt=last_pk)
            batch = list(rows[:batch_size])
            if not batch:
                return changed_total
            last_pk = batch[-1].pk
            changed = []
            for user in batch:
                level = compute_trust_level(
                    onboarded_at=user.onboarded_at,
                    activity=user.activity,
                    is_verified_artist=user.is_verified_artist,
                    reports_upheld=user.reports_upheld,
                    reports_rejected=user.reports_rejected,
                    active_strikes=user.active_strikes,
                    now=now,
                )
                if level != user.trust_level:
                    user.trust_level = level
                    user.trust_level_updated_at = now
                    changed.append(user)
            if changed:
                User.objects.bulk_update(changed, ["trust_level", "trust_level_updated_at"])
                changed_total += len(changed)
