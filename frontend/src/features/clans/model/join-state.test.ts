import { describe, expect, it } from "vitest";
import type { ClanDetails, ClanViewer } from "./clan";
import { joinState } from "./join-state";

const clan = (changes: Partial<ClanDetails> = {}, viewer: Partial<ClanViewer> = {}) => ({
  join_policy: "open" as const,
  member_count: 12,
  max_members: 50,
  viewer: { role: null, permissions: [], has_pending_application: false, ...viewer },
  ...changes,
});
const visitor = { isSignedIn: true, hasClan: false };

describe("joinState", () => {
  it("asks a signed-out visitor to sign in, whatever the clan's policy", () => {
    for (const join_policy of ["open", "approval", "invite"] as const) {
      expect(joinState(clan({ join_policy }), { isSignedIn: false, hasClan: false })).toBe("sign_in");
    }
  });

  it("offers Join for an open clan", () => {
    expect(joinState(clan(), visitor)).toBe("join");
  });

  it("offers Apply for a clan that reviews applicants", () => {
    expect(joinState(clan({ join_policy: "approval" }), visitor)).toBe("apply");
  });

  it("shows a sent application, even when the clan has filled up since", () => {
    const applied = { has_pending_application: true };
    expect(joinState(clan({ join_policy: "approval" }, applied), visitor)).toBe("pending");
    expect(joinState(clan({ member_count: 50 }, applied), visitor)).toBe("pending");
  });

  it("says a clan is invite only", () => {
    expect(joinState(clan({ join_policy: "invite" }), visitor)).toBe("invite_only");
  });

  it("says a clan is full", () => {
    expect(joinState(clan({ member_count: 50 }), visitor)).toBe("full");
    expect(joinState(clan({ member_count: 49 }), visitor)).toBe("join");
  });

  it("tells a member of another clan to leave it first", () => {
    expect(joinState(clan(), { isSignedIn: true, hasClan: true })).toBe("in_other_clan");
    expect(joinState(clan({ member_count: 50 }), { isSignedIn: true, hasClan: true })).toBe(
      "in_other_clan",
    );
  });

  it("knows a member of this clan, in any role and when it is full", () => {
    for (const role of ["leader", "co_leader", "officer", "member"] as const) {
      expect(
        joinState(clan({ member_count: 50 }, { role }), { isSignedIn: true, hasClan: true }),
      ).toBe("member");
    }
  });
});
