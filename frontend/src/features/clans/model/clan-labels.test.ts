import { describe, expect, it } from "vitest";
import {
  CLAN_FOCUSES,
  CLAN_ROLES,
  FOCUS_LABELS,
  JOIN_POLICIES,
  JOIN_POLICY_LABELS,
  awardLabel,
  memberCountLabel,
  roleTitle,
  seasonLabel,
} from "./clan-labels";

describe("roleTitle", () => {
  it("uses the clan's own title", () => {
    expect(roleTitle("leader", { leader: "Shadow Monarch" })).toBe("Shadow Monarch");
  });

  it("falls back to the standard name when the clan set none", () => {
    expect(CLAN_ROLES.map((role) => roleTitle(role, {}))).toEqual([
      "Leader",
      "Co-leader",
      "Officer",
      "Member",
    ]);
  });

  it("treats a blank title as not set", () => {
    expect(roleTitle("officer", { officer: "  " })).toBe("Officer");
  });

  it("doesn't borrow another role's title", () => {
    expect(roleTitle("member", { officer: "Captain" })).toBe("Member");
  });
});

describe("labels", () => {
  it("names every focus and join policy", () => {
    expect(CLAN_FOCUSES.map((focus) => FOCUS_LABELS[focus])).toEqual([
      "Art",
      "Cosplay",
      "Theory",
      "Watch-along",
      "General",
    ]);
    expect(JOIN_POLICIES.map((policy) => JOIN_POLICY_LABELS[policy])).toEqual([
      "Open to join",
      "By application",
      "Invite only",
    ]);
  });

  it("shows how full a clan is", () => {
    expect(memberCountLabel({ member_count: 12, max_members: 50 })).toBe("12 / 50 members");
  });
});

it("names the clan's place in the war season and its awards", () => {
  expect(seasonLabel({ season_rank: 2, season_vp: 7 })).toBe("#2 · 7 VP");
  expect(seasonLabel({ season_rank: null, season_vp: null })).toBeNull();
  expect(awardLabel({ season: 1, rank: 1 })).toBe("Champion, season 1");
});
