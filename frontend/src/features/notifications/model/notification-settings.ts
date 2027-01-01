import type { components } from "@/lib/api/schema";

export type NotificationSettings = components["schemas"]["NotificationSettingsOut"];
export type NotificationGroup = components["schemas"]["NotificationGroupOut"]["group"];
export type NotificationChoice = components["schemas"]["NotificationGroupOut"]["choice"];

export interface SettingsChange {
  groups?: Partial<Record<NotificationGroup, NotificationChoice>>;
}

export const CHOICE_LABELS: Record<NotificationChoice, string> = {
  popup: "Bell and popup",
  bell: "Bell only",
  off: "Off",
};

export const GROUP_TEXT: Record<NotificationGroup, { label: string; description: string }> = {
  comments: { label: "Comments and replies", description: "On your posts, and replies to you" },
  followers: { label: "Followers", description: "New people following you" },
  clan_requests: {
    label: "Invites and applications",
    description: "Invites, requests to join, and decisions",
  },
  clan_changes: {
    label: "Important clan changes",
    description: "Roles, removal and leadership. Always in the bell.",
  },
  clan_wars: { label: "Clan wars", description: "Matches, cancelled wars and results" },
};

export const GROUP_CARDS: { title: string; groups: NotificationGroup[] }[] = [
  { title: "People", groups: ["comments", "followers"] },
  { title: "Clans", groups: ["clan_requests", "clan_changes", "clan_wars"] },
];

/** The settings as they will be once the change is saved. */
export function withChange(
  settings: NotificationSettings,
  { groups = {} }: SettingsChange,
): NotificationSettings {
  return {
    ...settings,
    groups: settings.groups.map((row) => ({ ...row, choice: groups[row.group] ?? row.choice })),
  };
}
