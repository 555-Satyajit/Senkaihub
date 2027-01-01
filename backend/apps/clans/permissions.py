"""The one place that says what each clan role may do. Pure functions: no queries.

Roles are fixed. Clans can rename them (Clan.role_titles) but not change what they allow.
"""

from apps.clans.models import ClanRole

_OFFICER = (
    "review_applications",
    "invite",
    "moderate_content",
    "kick_members",
    "view_events",
)
_CO_LEADER = (*_OFFICER, "edit_clan", "manage_roles", "manage_vaults", "manage_rooms", "manage_war")
_LEADER = (*_CO_LEADER, "transfer_leadership", "disband")

_PERMISSIONS: dict[str, tuple[str, ...]] = {
    ClanRole.LEADER: _LEADER,
    ClanRole.CO_LEADER: _CO_LEADER,
    ClanRole.OFFICER: _OFFICER,
    ClanRole.MEMBER: (),
}

# Highest first.
ROLE_ORDER: tuple[str, ...] = tuple(_PERMISSIONS)


def has_permission(role: str | None, permission: str) -> bool:
    return permission in _PERMISSIONS.get(role, ())


def roles_with(permission: str) -> list[str]:
    return [role for role in ROLE_ORDER if has_permission(role, permission)]


def permissions_for(role: str | None) -> list[str]:
    return list(_PERMISSIONS.get(role, ()))


def roles_from(role: str) -> tuple[str, ...]:
    """This role and every higher one."""
    return ROLE_ORDER[: ROLE_ORDER.index(role) + 1]


def outranks(actor_role: str, target_role: str) -> bool:
    """Whether the actor's role is strictly higher than the target's."""
    return ROLE_ORDER.index(actor_role) < ROLE_ORDER.index(target_role)
