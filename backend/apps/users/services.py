import re

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.users import selectors
from apps.users.models import User
from common.blocklist import contains_blocked_term
from common.errors import RuleViolation

TERMS_VERSION = "2026-12-04"
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,24}$")
RESERVED_USERNAMES = frozenset(
    {"admin", "administrator", "senkaihub", "senkai", "moderator", "mod", "staff", "support",
     "system", "root", "official", "help", "security", "null", "undefined", "me", "api"}
)  # fmt: skip
AVATAR_COUNT = 380
AVATAR_RE = re.compile(r"^/avatars/(\d{1,3})\.svg$")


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


_USERNAME_ERRORS = {
    "invalid": ("invalid_username", "Use 3-24 letters, numbers, or underscores.", 400),
    "not_allowed": ("username_not_allowed", "That username is not allowed.", 400),
    "taken": ("username_taken", "That username is already taken.", 409),
}


def complete_onboarding(user: User, *, username: str, avatar_url: str, accept_terms: bool) -> User:
    if not user.needs_onboarding:
        raise RuleViolation("already_onboarded", "Your profile is already set up.", status=409)
    if not accept_terms:
        raise RuleViolation("terms_not_accepted", "Accept the Terms and Privacy Policy.")
    if problem := username_problem(username, user=user):
        raise RuleViolation(*_USERNAME_ERRORS[problem])
    _check_avatar(avatar_url)

    now = timezone.now()
    user.username = username
    user.avatar_url = avatar_url
    user.terms_version = TERMS_VERSION
    user.terms_accepted_at = now
    user.onboarded_at = now
    try:
        with transaction.atomic():
            user.save(
                update_fields=[
                    "username", "avatar_url", "terms_version", "terms_accepted_at", "onboarded_at",
                ]
            )  # fmt: skip
    except IntegrityError:
        # Another account claimed the name between the check and the save.
        raise RuleViolation(*_USERNAME_ERRORS["taken"]) from None
    return user
