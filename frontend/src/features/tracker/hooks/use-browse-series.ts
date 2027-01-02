"use client";

import { useCallback, useMemo } from "react";
import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { searchSeries } from "../api/tracker-api";
import type { KindFilter } from "../model/chronicles";
import type { Series } from "../model/series";

/** Paginated series catalogue query for the Akashic Records infinite scroll. */
export function useBrowseSeries(text: string, kind: KindFilter) {
  const trimmed = text.trim();
  const q = useDebouncedValue(trimmed, 300);
  const apiKind = kind === "all" ? null : kind;

  const query = useInfiniteQuery({
    queryKey: ["tracker", "browse", q, apiKind],
    queryFn: ({ pageParam, signal }) =>
      searchSeries({ q, kind: apiKind, cursor: pageParam }, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    placeholderData: keepPreviousData,
  });

  // Deduplicate by id in case popularity ranks shift while paginating.
  const items = useMemo<Series[]>(() => {
    const pages = query.data?.pages ?? [];
    const seen = new Set<number>();
    const unique: Series[] = [];
    for (const page of pages) {
      for (const item of page.items) {
        if (!seen.has(item.id)) {
          seen.add(item.id);
          unique.push(item);
        }
      }
    }
    return unique;
  }, [query.data?.pages]);

  const isRefreshing = trimmed !== q || query.isPlaceholderData;
  const isInitialError = query.isError && items.length === 0;
  const isNextPageError = query.isFetchNextPageError;

  const fetchNextPage = useCallback(() => {
    if (query.hasNextPage && !query.isFetchingNextPage && !isRefreshing) {
      void query.fetchNextPage();
    }
  }, [query, isRefreshing]);

  return {
    items,
    isPending: query.isPending,
    isRefreshing,
    isInitialError,
    isNextPageError,
    hasNextPage: Boolean(query.hasNextPage),
    isFetchingNextPage: query.isFetchingNextPage,
    fetchNextPage,
    retryInitial: () => void query.refetch(),
    retryNextPage: () => void query.fetchNextPage(),
  };
}
