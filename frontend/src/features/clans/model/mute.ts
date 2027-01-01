import type { MuteHours } from "./clan";

export const MUTE_LENGTHS: { hours: MuteHours; label: string }[] = [
  { hours: 1, label: "1 hour" },
  { hours: 24, label: "1 day" },
  { hours: 168, label: "7 days" },
];

const UNTIL = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" });

export const muteEnd = (iso: string) => UNTIL.format(new Date(iso));
