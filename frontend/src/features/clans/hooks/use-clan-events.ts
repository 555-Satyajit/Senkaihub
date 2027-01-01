"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { fetchClanEvents } from "../api/clan-events-api";
import { clanKeys } from "./clan-keys";
import { retryClanQuery } from "./use-clans";

export function useClanEvents(slug: string) {
  return useInfiniteQuery({
    queryKey: clanKeys.events(slug),
    queryFn: ({ pageParam }) => fetchClanEvents(slug, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor,
    retry: retryClanQuery,
  });
}
