import type { WarStanding } from "./war";

export const WAR_TABS = ["vote", "leaderboard"] as const;
export type WarTab = (typeof WAR_TABS)[number];

export const parseWarTab = (value: string | null): WarTab =>
  value === "leaderboard" ? "leaderboard" : "vote";

export const warTabHref = (tab: WarTab): string =>
  tab === "leaderboard" ? "/wars?tab=leaderboard" : "/wars";

/** Whether a row is the viewer's own clan. Every rank is given once. */
export const isOwnRow = (row: WarStanding, mine: WarStanding | null): boolean =>
  mine !== null && row.rank === mine.rank;

/** The row to keep in view at the bottom: the viewer's clan, unless its own row can be seen. */
export function pinnedRow(
  items: WarStanding[],
  mine: WarStanding | null,
  isOwnRowVisible: boolean,
): WarStanding | null {
  const isListed = items.some((row) => isOwnRow(row, mine));
  return isListed && isOwnRowVisible ? null : mine;
}
