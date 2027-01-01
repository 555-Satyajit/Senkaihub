"use client";

import { useMemo } from "react";
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { dedupePosts } from "@/features/feed";
import { fetchVaultPosts } from "../api/clan-vaults-api";
import { clanKeys } from "./clan-keys";
import { retryClanQuery } from "./use-clans";

/** The posts of a vault the viewer may read, and counts of the others. */
export function useVaultPosts(slug: string, vaultId: number) {
  const { user, isLoading } = useCurrentUser();
  const queryClient = useQueryClient();
  const query = useInfiniteQuery({
    queryKey: clanKeys.vaultPosts(slug, vaultId, user?.username ?? ""),
    queryFn: ({ pageParam, signal }) => fetchVaultPosts(slug, vaultId, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.nextCursor,
    enabled: !isLoading,
    staleTime: 0,
    retry: retryClanQuery,
  });
  const pages = query.data?.pages;
  const posts = useMemo(() => dedupePosts(pages?.flatMap((page) => page.posts) ?? []), [pages]);
  return {
    posts,
    /** Undefined while it isn't known. Every page has it; the last one is the newest. */
    locked: pages?.at(-1)?.locked,
    isLoading: query.isPending,
    /** The first page failed: there is nothing to show. */
    error: query.data ? null : query.error,
    /** A later page failed; the loaded posts stay. */
    isLoadMoreError: query.isFetchNextPageError,
    isLoadingMore: query.isFetchingNextPage,
    hasMore: query.hasNextPage,
    isFetching: query.isFetching,
    loadMore: () => void query.fetchNextPage(),
    retry: () => void query.refetch(),
    /** After one of the posts was edited or deleted: the counts change with it. */
    refresh: () => void queryClient.invalidateQueries({ queryKey: clanKeys.all }),
  };
}

export type VaultPosts = ReturnType<typeof useVaultPosts>;
