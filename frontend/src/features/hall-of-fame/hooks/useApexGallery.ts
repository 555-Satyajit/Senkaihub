"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useInfiniteQuery, useQueryClient, type InfiniteData } from "@tanstack/react-query";
import { dedupePosts, type PostShardResult } from "@/features/feed";
import { fetchApexGallery } from "../api/apex-api";
import type { ApexGalleryPage, ApexLane } from "../model/apex-types";
import { withShardResult } from "../model/gallery-cache";
import { apexKeys } from "./apex-keys";

interface UseApexGalleryOptions {
  category?: string;
  lane?: ApexLane;
}

/**
 * The Art Gallery with infinite scroll: attach `sentinelRef` to an element below the grid.
 * Each category and lane is its own query, so switching starts over and a late response for the
 * previous one never shows up.
 */
export function useApexGallery({ category = "all", lane = "trending" }: UseApexGalleryOptions = {}) {
  const queryClient = useQueryClient();
  // State, not a ref object: the sentinel may mount after the first page has loaded.
  const [sentinel, sentinelRef] = useState<HTMLElement | null>(null);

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
    queryKey: apexKeys.gallery(category, lane),
    queryFn: ({ pageParam }) => fetchApexGallery({ category, lane, cursor: pageParam }),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.nextCursor,
    staleTime: 60_000, // the server caches the first page for as long
  });

  // The ranking can shift between pages, so a post may come back on a later one.
  const items = useMemo(() => dedupePosts(data?.pages.flatMap((page) => page.items) ?? []), [data]);

  // After a failure, wait for retry() instead of asking again while the sentinel is in view.
  const canLoadMore = hasNextPage && !isFetching && !isFetchNextPageError;
  useEffect(() => {
    if (!sentinel || !canLoadMore) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) void fetchNextPage();
      },
      { rootMargin: "350px" },
    );
    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [sentinel, canLoadMore, fetchNextPage]);

  // A post can be cached under several categories and lanes. Without this, switching away and back
  // would show the count from before the shard.
  const recordShard = useCallback(
    (postId: string, result: PostShardResult) => {
      for (const query of queryClient.getQueryCache().findAll({ queryKey: apexKeys.galleries })) {
        queryClient.setQueryData<InfiniteData<ApexGalleryPage, string | null>>(
          query.queryKey,
          (cached) => cached && withShardResult(cached, postId, result),
          { updatedAt: query.state.dataUpdatedAt }, // the rest of the page is no fresher
        );
      }
    },
    [queryClient],
  );

  return {
    items,
    spotlight: data?.pages[0]?.spotlight ?? null,
    isLoading: isPending,
    isLoadingMore: isFetchingNextPage,
    hasMore: hasNextPage,
    /** The first page failed: there is nothing to show. */
    error: data ? null : (error?.message ?? null),
    /** A later page failed; the loaded items stay. */
    loadMoreError: isFetchNextPageError ? (error?.message ?? null) : null,
    retry: () => void (isFetchNextPageError ? fetchNextPage() : refetch()),
    sentinelRef,
    recordShard,
  };
}
