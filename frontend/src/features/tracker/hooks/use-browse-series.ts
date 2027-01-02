"use client";

import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { searchSeries } from "../api/tracker-api";
import type { KindFilter } from "../model/chronicles";

/** Paginated series catalogue query for the Akashic Records tab. */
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

  const items = query.data?.pages.flatMap((page) => page.items) ?? [];

  return {
    items,
    isPending: query.isPending,
    isRefreshing: trimmed !== q || query.isPlaceholderData,
    isError: query.isError,
    hasNextPage: Boolean(query.hasNextPage),
    isFetchingNextPage: query.isFetchingNextPage,
    fetchNextPage: () => void query.fetchNextPage(),
    retry: () => void query.refetch(),
  };
}
