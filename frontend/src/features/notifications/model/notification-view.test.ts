import { describe, expect, it } from "vitest";
import type { AppNotification, NotificationKind } from "./notification";
import { bellLabel, notificationView } from "./notification-view";

const base: AppNotification = {
  id: 1,
  kind: "follow",
  actor: { username: "aki", display_name: "Aki", avatar_url: "" },
  clan: { slug: "alpha", name: "Alpha", tag: "ALP", crest_url: "" },
  post: { public_id: "p1", title: "Dragon" },
  role: null,
  invite_code: null,
  is_new_leader: false,
  has_bye: false,
  war_outcome: null,
  about: null,
  is_upheld: null,
  reason: null,
  is_read: false,
  created_at: "2027-01-01T00:00:00Z",
};
const sentence = (fields: Partial<AppNotification>) => {
  const { subject, text } = notificationView({ ...base, ...fields });
  return `${subject} ${text}`;
};
const href = (fields: Partial<AppNotification>) => notificationView({ ...base, ...fields }).href;

describe("notificationView", () => {
  it.each<[NotificationKind, string, string | null]>([
    ["follow", "Aki started following you", "/profile/aki"],
    ["follow_request", "Aki asked to follow you", "/settings?section=private"],
    ["comment", "Aki commented on your post “Dragon”", "/post/p1"],
    ["reply", "Aki replied to you on “Dragon”", "/post/p1"],
    ["clan_application", "Aki asked to join Alpha", "/clan/alpha?tab=manage"],
    ["clan_accepted", "Alpha accepted your application. Welcome!", "/clan/alpha"],
    ["clan_rejected", "Alpha turned down your application", "/clan/alpha"],
    ["clan_kicked", "Alpha removed you from the clan", "/clan/alpha"],
    ["clan_leader_changed", "Alpha has a new leader", "/clan/alpha"],
    ["clan_disbanded", "Alpha was disbanded", null],
    ["war_matched", "Alpha has an opponent in this clan war. Time to draw!", "/clan/alpha?tab=wars"],
    ["war_cancelled", "Alpha has no war this week: it was cancelled", "/clan/alpha?tab=wars"],
    ["war_result", "Alpha finished its clan war", "/clan/alpha?tab=wars"],
  ])("%s", (kind, text, link) => {
    expect(sentence({ kind })).toBe(text);
    expect(href({ kind })).toBe(link);
  });

  it("links an invite to its own page", () => {
    const invited = { kind: "clan_invited", invite_code: "abc" } as const;
    expect(sentence(invited)).toBe("Aki invited you to join Alpha");
    expect(href(invited)).toBe("/invite/abc");
  });

  it("says how a war went", () => {
    expect(sentence({ kind: "war_matched", has_bye: true })).toBe(
      "Alpha has no opponent in this clan war and gets a point for it",
    );
    expect(sentence({ kind: "war_result", war_outcome: "win" })).toBe("Alpha won its clan war!");
    expect(sentence({ kind: "war_result", war_outcome: "loss" })).toBe("Alpha lost its clan war");
    expect(href({ kind: "war_result", clan: null })).toBeNull();
  });

  it("says what came of a report, and why something was removed", () => {
    expect(sentence({ kind: "report_decided", is_upheld: true })).toBe(
      "SenkaiHub agreed with your report",
    );
    expect(sentence({ kind: "report_decided", is_upheld: false })).toBe(
      "SenkaiHub found nothing against the rules in what you reported",
    );
    const removed = { kind: "content_removed", about: "comment", reason: "spam" } as const;
    expect(sentence(removed)).toBe(
      "SenkaiHub removed your comment for spam. You can appeal through Support",
    );
    expect(href(removed)).toBe("/support");
    expect(sentence({ kind: "export_ready" })).toBe("SenkaiHub has your data ready to download");
    expect(href({ kind: "export_ready" })).toBe("/settings?section=data");
  });

  it("names the new role", () => {
    expect(sentence({ kind: "clan_role_changed", role: "co_leader" })).toBe(
      "Alpha made you a co-leader",
    );
  });

  it("tells the new leader that it is them", () => {
    expect(sentence({ kind: "clan_leader_changed", is_new_leader: true })).toBe(
      "Alpha is yours to lead now",
    );
  });

  it("doesn't link to or name a clan that is hidden", () => {
    expect(sentence({ kind: "clan_kicked", clan: null })).toBe("A clan removed you from the clan");
    expect(href({ kind: "clan_kicked", clan: null })).toBeNull();
    expect(href({ kind: "clan_application", clan: null })).toBeNull();
  });

  it("uses the username of someone without a display name", () => {
    const actor = { username: "aki", display_name: "", avatar_url: "" };
    expect(sentence({ kind: "follow", actor })).toBe("aki started following you");
  });
});

it("puts the count in the bell's label", () => {
  expect(bellLabel(0)).toBe("Notifications");
  expect(bellLabel(2)).toBe("Notifications, 2 unread");
});
