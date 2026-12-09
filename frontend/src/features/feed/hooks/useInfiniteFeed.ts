"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { PostItem } from "../model/feed-types";
import { fetchFeedPosts } from "../api/feed-api";

export function useInfiniteFeed() {
  const [posts, setPosts] = useState<PostItem[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(true);
  const observerRef = useRef<IntersectionObserver | null>(null);

  useEffect(() => {
    let active = true;
    setIsLoading(true);
    fetchFeedPosts()
      .then((res) => {
        if (!active) return;
        setPosts(res.items);
        setNextCursor(res.nextCursor);
        setHasMore(Boolean(res.nextCursor));
      })
      .catch(() => {
        if (!active) return;
        setHasMore(false);
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const loadMore = useCallback(() => {
    if (isLoadingMore || !hasMore || !nextCursor) return;
    setIsLoadingMore(true);
    fetchFeedPosts(nextCursor)
      .then((res) => {
        setPosts((prev) => [...prev, ...res.items]);
        setNextCursor(res.nextCursor);
        setHasMore(Boolean(res.nextCursor));
      })
      .catch(() => {
        setHasMore(false);
      })
      .finally(() => {
        setIsLoadingMore(false);
      });
  }, [isLoadingMore, hasMore, nextCursor]);

  const sentinelRef = useCallback(
    (node: HTMLDivElement | null) => {
      if (isLoading || isLoadingMore) return;
      if (observerRef.current) observerRef.current.disconnect();
      if (!node || !hasMore) return;

      observerRef.current = new IntersectionObserver(
        (entries) => {
          if (entries[0].isIntersecting) {
            loadMore();
          }
        },
        { rootMargin: "400px" }
      );
      observerRef.current.observe(node);
    },
    [isLoading, isLoadingMore, hasMore, loadMore]
  );

  return {
    posts,
    isLoading,
    isLoadingMore,
    hasMore,
    loadMore,
    sentinelRef,
  };
}
