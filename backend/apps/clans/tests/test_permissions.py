import pytest

from apps.clans.permissions import has_permission, outranks, permissions_for

# The table from the spec: permission -> roles that have it.
STAFF = {"leader", "co_leader", "officer"}
MANAGERS = {"leader", "co_leader"}
TABLE = {
    "review_applications": STAFF,
    "invite": STAFF,
    "moderate_content": STAFF,
    "kick_members": STAFF,
    "view_events": STAFF,
    "edit_clan": MANAGERS,
    "manage_roles": MANAGERS,
    "manage_vaults": MANAGERS,
    "manage_rooms": MANAGERS,
    "manage_war": MANAGERS,
    "transfer_leadership": {"leader"},
    "disband": {"leader"},
}
ROLES = ["leader", "co_leader", "officer", "member"]


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("permission", TABLE)
def test_permission_table(role, permission):
    assert has_permission(role, permission) == (role in TABLE[permission])


@pytest.mark.parametrize("role", ROLES)
def test_permissions_for_lists_exactly_the_table(role):
    assert sorted(permissions_for(role)) == sorted(p for p in TABLE if role in TABLE[p])


def test_no_role_and_unknown_permissions_allow_nothing():
    assert not has_permission(None, "edit_clan")
    assert not has_permission("leader", "launch_missiles")
    assert permissions_for(None) == []


@pytest.mark.parametrize("actor", ROLES)
@pytest.mark.parametrize("target", ROLES)
def test_outranks_is_strict(actor, target):
    assert outranks(actor, target) == (ROLES.index(actor) < ROLES.index(target))
