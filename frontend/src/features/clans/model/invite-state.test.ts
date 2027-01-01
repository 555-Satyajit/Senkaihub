import { describe, expect, it } from "vitest";
import type { ClanInvitePreview } from "./clan";
import { inviteState, inviteUrl } from "./invite-state";

const invite = {
  clan: { slug: "alpha" },
  valid: true,
  is_direct: false,
  for_you: true,
} as ClanInvitePreview;
const newcomer = { isSignedIn: true, isKnown: true, clan: null };

describe("inviteState", () => {
  it("lets somebody without a clan join", () => {
    expect(inviteState(invite, newcomer)).toBe("can_join");
  });

  it("asks signed-out visitors to log in, also for a personal invite", () => {
    const visitor = { isSignedIn: false, isKnown: true, clan: null };
    expect(inviteState(invite, visitor)).toBe("sign_in");
    expect(inviteState({ ...invite, is_direct: true, for_you: null }, visitor)).toBe("sign_in");
  });

  it("says when it is for somebody else or no longer works", () => {
    expect(inviteState({ ...invite, for_you: false }, newcomer)).toBe("not_yours");
    expect(inviteState({ ...invite, valid: false }, newcomer)).toBe("expired");
  });

  it("offers no Join to somebody who has a clan", () => {
    expect(inviteState(invite, { ...newcomer, clan: { slug: "beta" } })).toBe("other_clan");
  });

  it("tells members they are in, even once the invite is used up", () => {
    const member = { ...newcomer, clan: { slug: "alpha" } };
    expect(inviteState({ ...invite, valid: false }, member)).toBe("member");
  });

  it("waits until it is known whether they have a clan", () => {
    expect(inviteState(invite, { ...newcomer, isKnown: false })).toBe("loading");
  });
});

it("builds the link to share", () => {
  expect(inviteUrl("https://example.com", "a-b_c")).toBe("https://example.com/invite/a-b_c");
});
