export const CLAN_TABS = ["feed", "chat", "wars", "members", "manage"] as const;
export type ClanTab = (typeof CLAN_TABS)[number];

export type ClanTool = "profile" | "applications" | "invites" | "bans" | "activity" | "danger";

const TOOLS: { tool: ClanTool; permissions: string[] }[] = [
  { tool: "applications", permissions: ["review_applications"] },
  { tool: "invites", permissions: ["invite"] },
  { tool: "profile", permissions: ["edit_clan"] },
  { tool: "bans", permissions: ["kick_members"] },
  { tool: "activity", permissions: ["view_events"] },
  { tool: "danger", permissions: ["transfer_leadership", "disband"] },
];

/** The management tools somebody with these permissions gets, in the order they are shown. */
export function clanTools(permissions: string[]): ClanTool[] {
  return TOOLS.filter((entry) => entry.permissions.some((p) => permissions.includes(p))).map(
    (entry) => entry.tool,
  );
}

/** The tab named in the URL, or the feed when it isn't one this viewer has. */
export function parseClanTab(value: string | null, canManage: boolean): ClanTab {
  const tab = CLAN_TABS.find((known) => known === value) ?? "feed";
  return tab === "manage" && !canManage ? "feed" : tab;
}

export function clanTabHref(slug: string, tab: ClanTab): string {
  return tab === "feed" ? `/clan/${slug}` : `/clan/${slug}?tab=${tab}`;
}
