import type { components } from "@/lib/api/schema";

export type NotificationSettings = components["schemas"]["NotificationSettingsOut"];
export type NotificationGroup = components["schemas"]["NotificationGroupOut"]["group"];
export type NotificationChoice = components["schemas"]["NotificationGroupOut"]["choice"];
export type QuietHours = components["schemas"]["QuietHoursOut"];
export type PauseChoice = NonNullable<components["schemas"]["NotificationSettingsIn"]["pause"]>;

export interface SettingsChange {
  groups?: Partial<Record<NotificationGroup, NotificationChoice>>;
  pause?: PauseChoice;
  quiet_hours?: QuietHours;
  hide_details?: boolean;
}

/** The saved settings with what is still being saved on top. */
export interface ShownSettings extends NotificationSettings {
  /** A pause that was just picked: only the server knows when it ends. */
  pickedPause?: PauseChoice;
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

/** In the order of the menu. */
export const PAUSE_LABELS: Record<PauseChoice, string> = {
  off: "Not paused",
  "1h": "For 1 hour",
  "8h": "For 8 hours",
  until_on: "Until turned back on",
};

export interface PauseView {
  /** "timed" is none of the choices: an hour that began ten minutes ago isn't "For 1 hour". */
  value: PauseChoice | "timed";
  label: string;
}

/** `hasEnded`: its time is over, although the settings were loaded before that. */
export function pauseView({ pause, pickedPause }: ShownSettings, hasEnded: boolean): PauseView {
  if (pickedPause) return { value: pickedPause, label: PAUSE_LABELS[pickedPause] };
  if (!pause.is_paused || hasEnded) return { value: "off", label: PAUSE_LABELS.off };
  if (!pause.until) return { value: "until_on", label: "Paused" };
  const time = new Date(pause.until).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  return { value: "timed", label: `Until ${time}` };
}

/** The settings as they will be once the change is saved. */
export function withChange(settings: ShownSettings, change: SettingsChange): ShownSettings {
  const { groups = {} } = change;
  return {
    ...settings,
    pickedPause: change.pause ?? settings.pickedPause,
    quiet_hours: change.quiet_hours ?? settings.quiet_hours,
    hide_details: change.hide_details ?? settings.hide_details,
    groups: settings.groups.map((row) => ({ ...row, choice: groups[row.group] ?? row.choice })),
  };
}
