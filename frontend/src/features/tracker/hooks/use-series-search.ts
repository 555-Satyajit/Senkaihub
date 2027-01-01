"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { searchSeries } from "../api/tracker-api";

/** Series whose title matches, asked for once the typing stops. */
export function useSeriesSearch(text: string) {
  const typed = text.trim();
  const q = useDebouncedValue(typed, 300);
  const isAsked = typed !== "";
  const query = useQuery({
    queryKey: ["tracker", "series", q],
    queryFn: ({ signal }) => searchSeries(q, signal),
    enabled: isAsked && q !== "",
    // The last matches stay up while the next ones load.
    placeholderData: keepPreviousData,
  });
  return {
    isAsked,
    series: query.data?.items ?? [],
    hasMore: Boolean(query.data?.next_cursor),
    /** What is shown doesn't answer the typed text yet. */
    isSearching: isAsked && (typed !== q || query.isPending || query.isPlaceholderData),
    isError: query.isError,
    retry: () => void query.refetch(),
  };
}
