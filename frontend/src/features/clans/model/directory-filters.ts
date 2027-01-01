import type { ClanFocus } from "./clan";
import { CLAN_FOCUSES } from "./clan-labels";

export type DirectorySort = "newest" | "members";

export const DIRECTORY_SORTS: { value: DirectorySort; label: string }[] = [
  { value: "newest", label: "Newest" },
  { value: "members", label: "Most members" },
];

export interface DirectoryFilters {
  q: string;
  focus: ClanFocus | null;
  sort: DirectorySort;
}

/** Reads the filters from the URL. Anything it doesn't recognise counts as not set. */
export function parseDirectoryFilters(params: { get(name: string): string | null }): DirectoryFilters {
  const focus = params.get("focus");
  return {
    q: (params.get("q") ?? "").trim(),
    focus: CLAN_FOCUSES.find((known) => known === focus) ?? null,
    sort: params.get("sort") === "members" ? "members" : "newest",
  };
}

/** The address of a view. Defaults are left out, so `/clans` is the plain directory. */
export function directoryHref({ q, focus, sort }: DirectoryFilters): string {
  const params = new URLSearchParams();
  if (q.trim()) params.set("q", q.trim());
  if (focus) params.set("focus", focus);
  if (sort !== "newest") params.set("sort", sort);
  const query = params.toString();
  return query ? `/clans?${query}` : "/clans";
}

export function hasDirectoryFilters({ q, focus }: DirectoryFilters): boolean {
  return Boolean(q || focus);
}

/** Counts non-default panel filters (focus + sort) for the mobile Filters button badge. */
export function countDirectoryPanelFilters({ focus, sort }: DirectoryFilters): number {
  return (focus ? 1 : 0) + (sort !== "newest" ? 1 : 0);
}
