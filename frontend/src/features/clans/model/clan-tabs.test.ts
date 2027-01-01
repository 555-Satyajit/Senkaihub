import { describe, expect, it } from "vitest";
import { clanTabHref, clanTools, parseClanTab } from "./clan-tabs";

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
    expect(parseClanTab("members", false)).toBe("members");
  });

  it("opens the feed for an unknown tab, or tools the viewer doesn't have", () => {
    expect(parseClanTab("vaults", true)).toBe("feed");
    expect(parseClanTab(null, true)).toBe("feed");
    expect(parseClanTab("manage", false)).toBe("feed");
    expect(parseClanTab("manage", true)).toBe("manage");
  });
});
