import { describe, expect, it } from "vitest";
import type { ClanRole, ClanViewer } from "./clan";
import { hasMemberActions, memberActions } from "./member-actions";

// As backend apps/clans/permissions.py hands them out.
const OFFICER = ["review_applications", "invite", "moderate_content", "kick_members", "view_events"];
const CO_LEADER = [...OFFICER, "edit_clan", "manage_roles", "manage_vaults", "manage_rooms", "manage_war"];
const PERMISSIONS: Record<ClanRole, string[]> = {
  leader: [...CO_LEADER, "transfer_leadership", "disband"],
  co_leader: CO_LEADER,
  officer: OFFICER,
  member: [],
};

const viewer = (role: ClanRole | null, permissions = role ? PERMISSIONS[role] : []): ClanViewer => ({
  role,
  permissions,
  has_pending_application: false,
});
const NONE = { roles: [], canKick: false, canBan: false, canMute: false, canTransfer: false };
const act = (own: ClanRole | null, target: ClanRole) => memberActions(viewer(own), { role: target });

describe("memberActions", () => {
  it("lets a leader do everything to everybody else", () => {
    const all = { canKick: true, canBan: true, canMute: true, canTransfer: true };
    expect(act("leader", "co_leader")).toEqual({ roles: ["officer", "member"], ...all });
    expect(act("leader", "officer")).toEqual({ roles: ["co_leader", "member"], ...all });
    expect(act("leader", "member")).toEqual({ roles: ["co_leader", "officer"], ...all });
  });

  it("lets a co-leader manage officers and members, but not appoint co-leaders", () => {
    const some = { canKick: true, canBan: true, canMute: true, canTransfer: false };
    expect(act("co_leader", "officer")).toEqual({ roles: ["member"], ...some });
    expect(act("co_leader", "member")).toEqual({ roles: ["officer"], ...some });
    expect(act("co_leader", "leader")).toEqual(NONE);
  });

  it("lets an officer remove members, and nothing else", () => {
    expect(act("officer", "member")).toEqual({ ...NONE, canKick: true, canBan: true, canMute: true });
    expect(act("officer", "co_leader")).toEqual(NONE);
    expect(act("officer", "leader")).toEqual(NONE);
  });

  it("gives a member and an outsider nothing, on anyone", () => {
    for (const target of ["leader", "co_leader", "officer", "member"] as const) {
      expect(act("member", target)).toEqual(NONE);
      expect(act(null, target)).toEqual(NONE);
    }
  });

  it("gives nobody anything on their own rank, so never on themselves", () => {
    for (const role of ["leader", "co_leader", "officer", "member"] as const) {
      expect(act(role, role)).toEqual(NONE);
    }
  });

  it("follows the server's permissions, not the role: a suspended clan allows nothing", () => {
    expect(hasMemberActions(memberActions(viewer("leader", []), { role: "member" }))).toBe(false);
    expect(hasMemberActions(act("officer", "member"))).toBe(true);
  });
});
