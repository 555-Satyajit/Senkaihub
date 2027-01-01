/**
 * Under "clans", so that whatever refreshes the clan pages (a change of role, a new member)
 * refreshes their wars too.
 */
export const warKeys = {
  all: ["clans", "wars"] as const,
  /** Per account: it says what the viewer may do. */
  front: (username: string) => ["clans", "wars", "front", username] as const,
  entries: (username: string) => ["clans", "wars", "entries", username] as const,
  results: (warId: number) => ["clans", "wars", "results", warId] as const,
  leaderboard: (season: number | null, username: string) =>
    ["clans", "wars", "leaderboard", username, season] as const,
  history: (slug: string) => ["clans", "wars", "history", slug] as const,
  /** On its own: a new answer would swap the drawings while somebody is choosing. */
  ballot: (username: string, round: number, hidden: string[]) =>
    ["war-ballot", username, round, ...hidden] as const,
};
