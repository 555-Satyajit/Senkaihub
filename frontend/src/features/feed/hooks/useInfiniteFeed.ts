"use client";

import { useState, useEffect, useCallback } from "react";
import { PostItem } from "../model/feed-types";
import { fetchFeedPosts } from "../api/feed-api";

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof Error && err.message ? err.message : fallback;
}

export function useInfiniteFeed() {
  const [posts, setPosts] = useState<PostItem[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loadMoreError, setLoadMoreError] = useState<string | null>(null);
  const [reloadCount, setReloadCount] = useState(0);

  useEffect(() => {
    let active = true;
    fetchFeedPosts()
      .then((res) => {
        if (!active) return;
        setPosts(res.items);
        setNextCursor(res.nextCursor);
        setHasMore(Boolean(res.nextCursor));
      })
      .catch((err) => {
        if (!active) return;
        // Keep hasMore as-is: an error is not the end of the feed.
        setError(errorMessage(err, "Failed to load the feed"));
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [reloadCount]);

  const retry = useCallback(() => {
    setIsLoading(true);
    setError(null);
    setReloadCount((n) => n + 1);
  }, []);

  const loadMore = useCallback(() => {
    if (isLoadingMore || !hasMore || !nextCursor || loadMoreError) return;
    setIsLoadingMore(true);
    fetchFeedPosts(nextCursor)
      .then((res) => {
        setPosts((prev) => {
          const seen = new Set(prev.map((p) => p.id));
          return [...prev, ...res.items.filter((p) => !seen.has(p.id))];
        });
        setNextCursor(res.nextCursor);
        setHasMore(Boolean(res.nextCursor));
      })
      .catch((err) => {
        setLoadMoreError(errorMessage(err, "Failed to load more posts"));
      })
      .finally(() => {
        setIsLoadingMore(false);
      });
  }, [isLoadingMore, hasMore, nextCursor, loadMoreError]);

  /** Clears a load-more failure so the next scroll (or button) tries again. */
  const retryLoadMore = useCallback(() => {
    setLoadMoreError(null);
  }, []);

  const updatePost = useCallback((updated: PostItem) => {
    setPosts((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
  }, []);

  const removePost = useCallback((postId: string) => {
    setPosts((prev) => prev.filter((p) => p.id !== postId));
  }, []);

  return {
    posts,
    isLoading,
    isLoadingMore,
    hasMore,
    error,
    loadMoreError,
    retry,
    retryLoadMore,
    loadMore,
    updatePost,
    removePost,
  };
}
