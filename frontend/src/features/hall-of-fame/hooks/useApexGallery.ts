"use client";

import { useEffect, useMemo, useState } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { dedupePosts } from "@/features/feed";
import { fetchApexGallery } from "../api/apex-api";
import type { ApexLane } from "../model/apex-types";
import { apexKeys } from "./apex-keys";
import { useRecordGalleryShard } from "./useRecordGalleryShard";

interface UseApexGalleryOptions {
  category?: string;
  lane?: ApexLane;
  /** False while the gallery isn't on screen, so nothing is requested. */
  enabled?: boolean;
}

/**
 * The Art Gallery with infinite scroll: attach `sentinelRef` to an element below the grid.
 * Each category and lane is its own query, so switching starts over and a late response for the
 * previous one never shows up.
 */
export function useApexGallery({
  category = "all",
  lane = "trending",
  enabled = true,
}: UseApexGalleryOptions = {}) {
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
    enabled,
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

  const recordShard = useRecordGalleryShard();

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
