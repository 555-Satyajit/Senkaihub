export const SEARCH_TABS = ["all", "clans", "series", "posts", "people"] as const;
export type SearchTab = (typeof SEARCH_TABS)[number];

export const SEARCH_TAB_LABELS: Record<SearchTab, string> = {
  all: "All",
  clans: "Clans",
  series: "Series",
  posts: "Posts",
  people: "People",
};

export function parseSearchTab(value: string | null): SearchTab {
  return SEARCH_TABS.find((tab) => tab === value) ?? "all";
}

export function searchHref(q = "", tab: SearchTab = "all"): string {
  const params = new URLSearchParams();
  const trimmed = q.trim();
  if (trimmed) params.set("q", trimmed);
  if (tab !== "all") params.set("tab", tab);
  const query = params.toString();
  return query ? `/search?${query}` : "/search";
}

export const RECENT_SEARCHES_KEY = "senkaihub:recent-searches:v1";
const MAX_RECENT = 8;

export function readRecentSearches(): string[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(RECENT_SEARCHES_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item): item is string => typeof item === "string" && item.trim().length > 0).slice(0, MAX_RECENT);
  } catch {
    return [];
  }
}

export function writeRecentSearches(items: string[]): string[] {
  const clean = items.slice(0, MAX_RECENT);
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(clean));
    } catch {
      // Storage may be unavailable or full in private browsing modes.
    }
  }
  return clean;
}

export function addRecentSearch(current: string[], raw: string): string[] {
  const term = raw.trim();
  if (!term) return current;
  const deduped = current.filter((item) => item.toLowerCase() !== term.toLowerCase());
  return writeRecentSearches([term, ...deduped]);
}

export function removeRecentSearch(current: string[], term: string): string[] {
  return writeRecentSearches(current.filter((item) => item !== term));
}

export function clearRecentSearches(): string[] {
  return writeRecentSearches([]);
}
