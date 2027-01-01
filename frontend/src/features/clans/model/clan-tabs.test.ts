import { describe, expect, it } from "vitest";
import { clanTabHref, clanTabs, clanTools, parseClanTab } from "./clan-tabs";

const outsider = { isMember: false, canManage: false };
const member = { isMember: true, canManage: false };
const officer = { isMember: true, canManage: true };

describe("clanTools", () => {
  it("gives each permission its own tool", () => {
    expect(clanTools(["review_applications", "kick_members"])).toEqual(["applications", "bans"]);
    expect(clanTools(["edit_clan"])).toEqual(["profile"]);
    expect(clanTools(["view_events", "invite"])).toEqual(["invites", "activity"]);
    expect(clanTools(["transfer_leadership", "disband"])).toEqual(["danger"]);
  });

  it("gives an ordinary member none", () => {
    expect(clanTools([])).toEqual([]);
    expect(clanTools(["moderate_content"])).toEqual([]);
  });
});

describe("clan tabs in the URL", () => {
  it("restores the tab from its address", () => {
    expect(clanTabHref("shadow-garden", "members")).toBe("/clan/shadow-garden?tab=members");
    expect(clanTabHref("shadow-garden", "feed")).toBe("/clan/shadow-garden");
    expect(parseClanTab("members", outsider)).toBe("members");
  });

  it("opens the feed for an unknown tab, or one the viewer doesn't have", () => {
    expect(parseClanTab("treasury", officer)).toBe("feed");
    expect(parseClanTab(null, officer)).toBe("feed");
    expect(parseClanTab("manage", member)).toBe("feed");
    expect(parseClanTab("manage", officer)).toBe("manage");
    expect(parseClanTab("vaults", outsider)).toBe("feed");
    expect(parseClanTab("vaults", member)).toBe("vaults");
    expect(parseClanTab("chat", outsider)).toBe("feed");
    expect(parseClanTab("chat", member)).toBe("chat");
  });

  it("shows the vaults and the chat to members only", () => {
    expect(clanTabs(outsider)).toEqual(["feed", "wars", "members"]);
    expect(clanTabs(member)).toEqual(["feed", "vaults", "chat", "wars", "members"]);
    expect(clanTabs(officer)).toContain("manage");
  });
});
