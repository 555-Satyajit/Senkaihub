"use client";

import { useEffect, useRef } from "react";

/** Put the returned ref on an element below a list: `loadMore` runs as it comes near the screen. */
export function useLoadMoreOnScroll(loadMore: () => void, isEnabled: boolean) {
  const sentinelRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const sentinel = sentinelRef.current;
    if (!sentinel || !isEnabled) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) loadMore();
      },
      // Fetches the next batch before the reader gets to the end.
      { rootMargin: "350px", threshold: 0.1 },
    );
    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [isEnabled, loadMore]);

  return sentinelRef;
}
