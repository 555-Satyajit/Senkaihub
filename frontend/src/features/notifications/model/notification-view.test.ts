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
    ["comment", "Aki commented on your post “Dragon”", "/post/p1"],
    ["reply", "Aki replied to you on “Dragon”", "/post/p1"],
    ["clan_application", "Aki asked to join Alpha", "/clan/alpha?tab=manage"],
    ["clan_accepted", "Alpha accepted your application. Welcome!", "/clan/alpha"],
    ["clan_rejected", "Alpha turned down your application", "/clan/alpha"],
    ["clan_kicked", "Alpha removed you from the clan", "/clan/alpha"],
    ["clan_leader_changed", "Alpha has a new leader", "/clan/alpha"],
    ["clan_disbanded", "Alpha was disbanded", null],
  ])("%s", (kind, text, link) => {
    expect(sentence({ kind })).toBe(text);
    expect(href({ kind })).toBe(link);
  });

  it("links an invite to its own page", () => {
    const invited = { kind: "clan_invited", invite_code: "abc" } as const;
    expect(sentence(invited)).toBe("Aki invited you to join Alpha");
    expect(href(invited)).toBe("/invite/abc");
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
