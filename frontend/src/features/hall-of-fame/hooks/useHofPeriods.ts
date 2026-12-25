"use client";

import { useMemo } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { fetchHofPeriods } from "../api/apex-api";
import type { ApexPeriodType } from "../model/apex-types";
import { apexKeys } from "./apex-keys";

interface UseHofPeriodsOptions {
  periodType: ApexPeriodType;
  scope?: string;
}

/** The archive of periods that have winners, newest first. */
export function useHofPeriods({ periodType, scope = "all" }: UseHofPeriodsOptions) {
  const {
    data,
    error,
    isPending,
    isFetching,
    hasNextPage,
    isFetchingNextPage,
    isFetchNextPageError,
    fetchNextPage,
    refetch,
  } = useInfiniteQuery({
    queryKey: apexKeys.hofPeriods(periodType, scope),
    queryFn: ({ pageParam }) => fetchHofPeriods({ periodType, scope, cursor: pageParam }),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.nextCursor,
    staleTime: 60_000,
  });
  const periods = useMemo(() => data?.pages.flatMap((page) => page.items) ?? [], [data]);

  return {
    periods,
    isLoading: isPending,
    isLoadingMore: isFetchingNextPage,
    hasMore: hasNextPage,
    loadMore: () => {
      if (hasNextPage && !isFetching) void fetchNextPage();
    },
    /** The first page failed. */
    error: data ? null : (error?.message ?? null),
    /** A later page failed; loadMore() or retry() tries again. */
    loadMoreError: isFetchNextPageError ? (error?.message ?? null) : null,
    retry: () => void (isFetchNextPageError ? fetchNextPage() : refetch()),
  };
}
