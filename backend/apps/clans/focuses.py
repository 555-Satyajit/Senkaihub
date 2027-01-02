"""The focus tags a clan can choose from. Admins manage them."""

from apps.clans.models import ClanFocus
from common.errors import RuleViolation

DEFAULT_SLUG = "general"


def active_focuses() -> list[ClanFocus]:
    return list(ClanFocus.objects.filter(is_active=True))


def _invalid_focus(message: str) -> RuleViolation:
    return RuleViolation("invalid_focus", message, field="focus")


def focus_to_use(slug: str | None) -> ClanFocus:
    """The active tag with this slug. Without a slug it is the default, or else the first one."""
    active = active_focuses()
    if slug is None:
        chosen = next((focus for focus in active if focus.slug == DEFAULT_SLUG), None)
        chosen = chosen or next(iter(active), None)
    else:
        chosen = next((focus for focus in active if focus.slug == slug), None)
    if chosen is None:
        raise _invalid_focus("Pick one of the listed focuses.")
    return chosen
