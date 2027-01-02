"use client";

import { useEffect, useRef } from "react";

/**
 * Triggers `loadMore` as the returned sentinel enters the viewport (with pre-fetch margin).
 * Pass `itemCount` so the observer re-checks if a loaded batch still leaves the sentinel visible
 * on tall screens.
 */
export function useLoadMoreOnScroll(
  loadMore: () => void,
  isEnabled: boolean,
  itemCount = 0,
) {
  const sentinelRef = useRef<HTMLDivElement | null>(null);
  const loadMoreRef = useRef(loadMore);

  useEffect(() => {
    loadMoreRef.current = loadMore;
  }, [loadMore]);

  useEffect(() => {
    const sentinel = sentinelRef.current;
    if (!sentinel || !isEnabled || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) loadMoreRef.current();
      },
      { rootMargin: "400px", threshold: 0.05 },
    );
    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [isEnabled, itemCount]);

  return sentinelRef;
}
