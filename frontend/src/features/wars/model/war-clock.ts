import type { WarFront } from "./war";

const SECOND = 1000;
const MINUTE = 60 * SECOND;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

/** How often to ask while the server hasn't caught up with its own schedule yet. */
export const LATE_POLL_MS = 30 * SECOND;
const MAX_POLL_MS = 5 * MINUTE;

/** The server's time at `now`, from the time it gave when it answered. */
export function serverTime(answeredAt: string, receivedAt: number, now: number): number {
  return Date.parse(answeredAt) + Math.max(0, now - receivedAt);
}

/** When the status should change next: the end of this phase, or the opening of the next war. */
export function nextChangeAt({ war, schedule }: WarFront): number {
  switch (war?.status) {
    case "registration":
      return Date.parse(war.registration_closes_at);
    case "submission":
      return Date.parse(war.submissions_close_at);
    case "voting":
      return Date.parse(war.voting_closes_at);
    case "review":
      return Date.parse(war.results_at);
    default:
      return Date.parse(schedule.next_opens_at);
  }
}

/** How long to wait before asking again: until the phase ends, then every 30 seconds. */
export function pollDelay(front: WarFront | undefined, receivedAt: number, now: number): number {
  if (!front) return MAX_POLL_MS;
  const left = nextChangeAt(front) - serverTime(front.schedule.server_time, receivedAt, now);
  return left <= 0 ? LATE_POLL_MS : Math.min(left + SECOND, MAX_POLL_MS);
}

/** "2 days 4 hours", "3 hours 12 minutes", "4 minutes 9 seconds". The two largest units. */
export function countdownText(ms: number): string {
  const units: [number, string][] = [
    [DAY, "day"],
    [HOUR, "hour"],
    [MINUTE, "minute"],
    [SECOND, "second"],
  ];
  const left = Math.max(0, Math.ceil(ms / SECOND) * SECOND);
  const first = units.findIndex(([size]) => left >= size);
  if (first === -1) return "0 seconds";
  let rest = left;
  return units
    .slice(first, first + 2)
    .map(([size, name]) => {
      const count = Math.floor(rest / size);
      rest -= count * size;
      return count === 0 ? "" : `${count} ${name}${count === 1 ? "" : "s"}`;
    })
    .filter(Boolean)
    .join(" ");
}

/** A moment in the viewer's own time zone, e.g. "Mon, Jan 4, 5:30 AM". */
export function localTime(moment: string | number, timeZone?: string): string {
  return new Intl.DateTimeFormat("en", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  }).format(new Date(moment));
}
