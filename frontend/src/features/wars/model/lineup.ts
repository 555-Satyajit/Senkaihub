import type { WarEntry } from "./war";

export const LINEUP_SIZE = 3;

/** The saved lineup, as entry ids in the order of their duels. */
export function savedLineup(entries: WarEntry[]): number[] {
  return entries
    .filter((entry) => entry.slot !== null)
    .sort((a, b) => (a.slot ?? 0) - (b.slot ?? 0))
    .map((entry) => entry.id);
}

/** Without the drawings that were withdrawn meanwhile. */
export function presentOnly(lineup: number[], entries: WarEntry[]): number[] {
  return lineup.filter((id) => entries.some((entry) => entry.id === id));
}

/** Add it at the end or take it out. A full lineup takes no more. */
export function toggleEntry(lineup: number[], id: number): number[] {
  if (lineup.includes(id)) return lineup.filter((other) => other !== id);
  return lineup.length < LINEUP_SIZE ? [...lineup, id] : lineup;
}

/** One place up (-1) or down (1). Nothing happens at either end. */
export function moveEntry(lineup: number[], id: number, by: -1 | 1): number[] {
  const from = lineup.indexOf(id);
  const to = from + by;
  if (from === -1 || to < 0 || to >= lineup.length) return lineup;
  const next = [...lineup];
  [next[from], next[to]] = [next[to], next[from]];
  return next;
}

export function isSameLineup(a: number[], b: number[]): boolean {
  return a.length === b.length && a.every((id, index) => id === b[index]);
}

/** What happens to the places that are still free once submissions close. */
export function lineupHint(lineup: number[], entryCount: number): string {
  const free = LINEUP_SIZE - lineup.length;
  if (free === 0) return "All three places are taken.";
  const spare = entryCount - lineup.length;
  if (spare >= free) return "Free places go to the earliest other entries.";
  return "With fewer than three drawings, your clan loses the duels it has none for.";
}
