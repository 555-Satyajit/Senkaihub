const SHORTEST_MS = 1_000;
const LONGEST_MS = 30_000;

/**
 * How long to wait before connecting again after `failures` failures in a row: longer each time,
 * and random, so that everybody who lost the server at once doesn't come back at once.
 */
export function reconnectDelay(failures: number, random: () => number = Math.random): number {
  const ceiling = Math.min(LONGEST_MS, SHORTEST_MS * 2 ** (failures + 1));
  return Math.round(ceiling / 2 + (random() * ceiling) / 2);
}
