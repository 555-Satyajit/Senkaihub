"use client";

import { useCallback, useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { searchClans, searchSeries } from "../api/search-api";
import {
  addRecentSearch,
  clearRecentSearches,
  readRecentSearches,
  removeRecentSearch,
} from "../model/search-types";

export const searchKeys = {
  all: ["search"] as const,
  clans: (q: string) => [...searchKeys.all, "clans", q] as const,
  series: (q: string) => [...searchKeys.all, "series", q] as const,
};

/** Debounces free-text search input so rapid typing does not flood the API. */
export function useDebouncedQuery(value: string, delayMs = 250): string {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}

/** Live search against existing clans and tracker series endpoints. */
export function useSearchResults(rawQuery: string) {
  const q = rawQuery.trim();
  const enabled = q.length > 0;

  const clans = useQuery({
    queryKey: searchKeys.clans(q),
    queryFn: ({ signal }) => searchClans(q, signal),
    enabled,
    staleTime: 30_000,
  });

  const series = useQuery({
    queryKey: searchKeys.series(q),
    queryFn: ({ signal }) => searchSeries(q, signal),
    enabled,
    staleTime: 30_000,
  });

  return { q, enabled, clans, series };
}

/** Recent search history kept locally in the browser. */
export function useRecentSearches() {
  const [items, setItems] = useState<string[]>([]);

  useEffect(() => {
    const timer = setTimeout(() => setItems(readRecentSearches()), 0);
    return () => clearTimeout(timer);
  }, []);

  const add = useCallback((term: string) => {
    setItems((prev) => addRecentSearch(prev, term));
  }, []);

  const remove = useCallback((term: string) => {
    setItems((prev) => removeRecentSearch(prev, term));
  }, []);

  const clear = useCallback(() => {
    setItems(clearRecentSearches());
  }, []);

  return { items, add, remove, clear };
}
