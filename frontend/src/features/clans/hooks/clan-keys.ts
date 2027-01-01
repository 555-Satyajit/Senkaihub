import type { DirectoryFilters } from "../model/directory-filters";

/** Everything starts with "clans", so invalidating `all` refreshes every clan query. */
export const clanKeys = {
  all: ["clans"] as const,
  list: (filters: DirectoryFilters) => ["clans", "list", filters] as const,
  /** Per account, so signing in as somebody else never shows the last person's clan. */
  mine: (username: string) => ["clans", "mine", username] as const,
  detail: (slug: string) => ["clans", "detail", slug] as const,
  members: (slug: string) => ["clans", "members", slug] as const,
  applications: (slug: string) => ["clans", "applications", slug] as const,
  pinned: (slug: string) => ["clans", "pinned", slug] as const,
  invites: (slug: string) => ["clans", "invites", slug] as const,
  invite: (code: string, username: string) => ["clans", "invite", code, username] as const,
  events: (slug: string) => ["clans", "events", slug] as const,
  /** Per account too: progress and open posts are the viewer's own. */
  vaults: (slug: string, username: string) => ["clans", "vaults", username, slug] as const,
  /** The posts of every vault. They hold what the viewer's progress had opened. */
  allVaultPosts: ["clans", "vault-posts"] as const,
  vaultPosts: (slug: string, vaultId: number, username: string) =>
    ["clans", "vault-posts", username, slug, vaultId] as const,
  bans: (slug: string) => ["clans", "bans", slug] as const,
};
