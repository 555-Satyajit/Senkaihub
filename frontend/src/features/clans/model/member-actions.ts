import type { AssignableRole, ClanRole, ClanViewer } from "./clan";
import { CLAN_ROLES } from "./clan-labels";

export interface MemberActions {
  /** The roles this member can be given. */
  roles: AssignableRole[];
  canKick: boolean;
  canBan: boolean;
  /** Keep them from writing in the chat for a while, or allow it again. */
  canMute: boolean;
  canTransfer: boolean;
}

const rank = (role: ClanRole) => CLAN_ROLES.indexOf(role);

/**
 * What the viewer may do to a member. The server decides the same way: a permission, and only
 * towards roles strictly below one's own, which also rules out oneself.
 */
export function memberActions(viewer: ClanViewer, target: { role: ClanRole }): MemberActions {
  const own = viewer.role;
  if (!own || rank(target.role) <= rank(own)) {
    return { roles: [], canKick: false, canBan: false, canMute: false, canTransfer: false };
  }
  const can = (permission: string) => viewer.permissions.includes(permission);
  const canRemove = can("kick_members");
  return {
    roles: can("manage_roles")
      ? CLAN_ROLES.filter(
          (role): role is AssignableRole =>
            role !== "leader" && role !== target.role && rank(role) > rank(own),
        )
      : [],
    canKick: canRemove,
    canBan: canRemove,
    canMute: canRemove,
    canTransfer: can("transfer_leadership"),
  };
}

export function hasMemberActions({ roles, canKick, canBan, canTransfer }: MemberActions): boolean {
  return roles.length > 0 || canKick || canBan || canTransfer;
}
