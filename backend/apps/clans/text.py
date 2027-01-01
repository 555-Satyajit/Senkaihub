"""Cleans and checks the text people give a clan. Everything is stored as plain text."""

import re
import unicodedata

from apps.clans.models import ClanRole
from common.blocklist import contains_blocked_term
from common.errors import RuleViolation
from common.sanitize import plain_text

NAME_MIN, NAME_MAX = 3, 40
TAG_RE = re.compile(r"[A-Za-z0-9]{2,5}")
MOTTO_MAX = 160
DESCRIPTION_MAX = 1000
TITLE_MAX = 30


def _not_allowed(field: str) -> RuleViolation:
    return RuleViolation("not_allowed", "That text is not allowed.", field=field)


def clean_name(value: str) -> str:
    # Characters that don't show (zero-width space and the like) would let a copy of another
    # clan's name pass as a different one.
    shown = "".join(ch for ch in plain_text(value) if unicodedata.category(ch) != "Cf")
    name = " ".join(shown.split())
    # A name of only symbols, or of characters that don't show, can't be read or searched.
    if not NAME_MIN <= len(name) <= NAME_MAX or not any(ch.isalnum() for ch in name):
        raise RuleViolation(
            "invalid_name",
            f"Use {NAME_MIN}-{NAME_MAX} characters, with at least one letter or number.",
            field="name",
        )
    if contains_blocked_term(name):
        raise _not_allowed("name")
    return name


def clean_tag(value: str) -> str:
    tag = value.strip()
    if not TAG_RE.fullmatch(tag):
        raise RuleViolation("invalid_tag", "Use 2-5 letters or numbers.", field="tag")
    if contains_blocked_term(tag):
        raise _not_allowed("tag")
    return tag.upper()


def clean_text(value: str, *, field: str, max_length: int, check_terms: bool = True) -> str:
    """Longer text, line breaks kept.

    Blocked terms are looked for one word at a time: the check ignores spaces, so a whole
    sentence would be refused for letters that only meet across words ("was hit").
    """
    text = plain_text(value).strip()
    if len(text) > max_length:
        raise RuleViolation(
            "validation_error", f"Use at most {max_length} characters.", status=422, field=field
        )
    if check_terms and any(contains_blocked_term(word) for word in text.split()):
        raise _not_allowed(field)
    return text


def clean_line(value: str, *, field: str, max_length: int) -> str:
    """Like clean_text, on a single line."""
    return clean_text(" ".join(value.split()), field=field, max_length=max_length)


def clean_role_titles(titles: dict[str, str]) -> dict[str, str]:
    """Custom titles by role key. A blank one means "use the default" and is dropped."""
    cleaned = {
        role: clean_line(titles[role], field=f"role_titles.{role}", max_length=TITLE_MAX)
        for role in ClanRole.values
        if role in titles
    }
    return {role: title for role, title in cleaned.items() if title}


# How each editable text field of a clan is cleaned.
CLEANERS = {
    "name": clean_name,
    "motto": lambda value: clean_line(value, field="motto", max_length=MOTTO_MAX),
    "description": lambda value: clean_text(value, field="description", max_length=DESCRIPTION_MAX),
    "role_titles": clean_role_titles,
}
