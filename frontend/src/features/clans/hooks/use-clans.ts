"use client";

import { useMemo } from "react";
import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { ApiRequestError } from "@/lib/api/errors";
import { fetchClan, fetchClanMembers, fetchClans, fetchMyClan } from "../api/clans-api";
import type { ClanDetails } from "../model/clan";
import type { DirectoryFilters } from "../model/directory-filters";
import { clanKeys } from "./clan-keys";

/** An answer below 500 (not found, not allowed) won't change on a second try. */
export const retryClanQuery = (failureCount: number, error: unknown) =>
  !(error instanceof ApiRequestError && error.status < 500) && failureCount < 2;

/** The directory, a page at a time. */
export function useClans(filters: DirectoryFilters) {
  const query = useInfiniteQuery({
    queryKey: clanKeys.list(filters),
    queryFn: ({ pageParam, signal }) => fetchClans(filters, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor,
    // The last results stay up, dimmed, while a new search loads.
    placeholderData: keepPreviousData,
    staleTime: 30_000,
    retry: retryClanQuery,
  });

  // Member counts change between pages, so a clan may come back on a later one.
  const clans = useMemo(() => {
    const items = query.data?.pages.flatMap((page) => page.items) ?? [];
    return [...new Map(items.map((clan) => [clan.slug, clan])).values()];
  }, [query.data]);

  return {
    clans,
    isLoading: query.isPending,
    isUpdating: query.isPlaceholderData,
    isLoadingMore: query.isFetchingNextPage,
    hasMore: query.hasNextPage,
    /** The first page failed: there is nothing to show. */
    error: query.data ? null : query.error,
    /** A later page failed; the loaded clans stay. */
    loadMoreError: query.isFetchNextPageError ? query.error : null,
    loadMore: () => void query.fetchNextPage(),
    retry: () => void query.refetch(),
  };
}

export function useClan(slug: string, initialData?: ClanDetails) {
  return useQuery({
    queryKey: clanKeys.detail(slug),
    queryFn: () => fetchClan(slug),
    initialData,
    staleTime: 15_000,
    retry: retryClanQuery,
  });
}

/** The signed-in person's clan and open applications. Asks nothing for a signed-out visitor. */
export function useMyClan() {
  const { user, isLoading, isError: isUserError, refetch: refetchUser } = useCurrentUser();
  const isAsked = Boolean(user) && !user?.needs_onboarding;
  const query = useQuery({
    queryKey: clanKeys.mine(user?.username ?? ""),
    queryFn: fetchMyClan,
    enabled: isAsked,
    staleTime: 30_000,
    retry: retryClanQuery,
  });
  // Not knowing who is visiting leaves the answer open too. Once their clan is known it stays:
  // a later refresh that fails must not take the page's buttons away.
  const isError = user ? isAsked && !query.data && query.isError : isUserError;
  return {
    clan: query.data?.clan ?? null,
    pendingApplications: query.data?.pending_applications ?? [],
    /** False until it is certain whether the visitor has a clan. */
    isKnown: !isLoading && !isError && (!isAsked || Boolean(query.data)),
    /** It couldn't be found out. Otherwise, while `isKnown` is false, it is still loading. */
    isError,
    /** Checks the session too: when it ended, the visitor is simply signed out. */
    retry: () => {
      void refetchUser();
      if (isAsked) void query.refetch();
    },
  };
}

export function useClanMembers(slug: string) {
  return useQuery({
    queryKey: clanKeys.members(slug),
    queryFn: () => fetchClanMembers(slug),
    staleTime: 15_000,
    retry: retryClanQuery,
  });
}
