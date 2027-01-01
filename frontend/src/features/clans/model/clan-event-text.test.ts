import { describe, expect, it } from "vitest";
import type { ClanEventEntry } from "./clan";
import { clanEventText } from "./clan-event-text";

const text = (fields: Partial<ClanEventEntry>) =>
  clanEventText({
    id: 1,
    kind: "created",
    actor: "aki",
    target: "ren",
    role: null,
    fields: [],
    reason: null,
    was_declined: false,
    created_at: "2027-01-01T00:00:00Z",
    ...fields,
  });

describe("clanEventText", () => {
  it.each<[Partial<ClanEventEntry>, string]>([
    [{ kind: "updated", fields: ["motto"] }, "@aki changed the clan’s motto"],
    [
      { kind: "updated", fields: ["banner", "join_policy", "name"] },
      "@aki changed the clan’s banner, way to join and name",
    ],
    [{ kind: "joined" }, "@ren joined, let in by @aki"],
    [{ kind: "joined", actor: "ren" }, "@ren joined"],
    [{ kind: "left", target: "aki" }, "@aki left"],
    [{ kind: "role_changed", role: "co_leader" }, "@aki changed @ren’s role to co-leader"],
    [{ kind: "leader_changed" }, "@aki handed the clan to @ren"],
    [{ kind: "invite_created", target: null }, "@aki created an invite link"],
    [{ kind: "invite_revoked" }, "@aki withdrew the invite for @ren"],
    [
      { kind: "invite_revoked", actor: "ren", was_declined: true },
      "@ren declined their invite",
    ],
  ])("%o", (fields, expected) => {
    expect(text(fields)).toBe(expected);
  });

  it("explains what nobody in the clan did", () => {
    const nobody = { actor: null, target: null };
    expect(text({ kind: "suspended", ...nobody })).toBe("SenkaiHub suspended the clan");
    expect(text({ kind: "left", reason: "account_deleted", ...nobody })).toBe(
      "A member left because their account was deleted",
    );
    expect(text({ kind: "leader_changed", reason: "inactive", actor: null })).toBe(
      "@ren became the leader because the last one was inactive",
    );
  });

  it("copes with deleted accounts", () => {
    expect(text({ kind: "kicked", actor: null, target: null })).toBe("Someone removed someone");
  });
});
