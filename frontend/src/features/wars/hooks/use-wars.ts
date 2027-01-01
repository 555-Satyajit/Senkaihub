"use client";

import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { retryClanQuery, useClanMutation } from "@/features/clans";
import {
  enterWar,
  fetchClanWars,
  fetchLeaderboard,
  fetchWarEntries,
  fetchWarResults,
  registerClan,
  saveLineup,
  withdrawClan,
  withdrawEntry,
} from "../api/wars-api";
import { warKeys } from "./war-keys";

// Each refreshes everything about clans afterwards, also after a refusal (useClanMutation).
export const useRegisterClan = () => useClanMutation<void, void>(registerClan);
export const useWithdrawClan = () => useClanMutation<void, void>(withdrawClan);
export const useEnterWar = () => useClanMutation(enterWar);
export const useWithdrawEntry = () => useClanMutation<void, void>(withdrawEntry);
export const useSaveLineup = () => useClanMutation(saveLineup);

/** The viewer's own entry, or their clan's for those who choose the lineup. */
export function useWarEntries() {
  const { user } = useCurrentUser();
  return useQuery({
    queryKey: warKeys.entries(user?.username ?? ""),
    queryFn: fetchWarEntries,
    enabled: Boolean(user),
    retry: retryClanQuery,
  });
}

export function useWarResults(warId: number) {
  return useQuery({
    queryKey: warKeys.results(warId),
    queryFn: () => fetchWarResults(warId),
    staleTime: 60_000,
    retry: retryClanQuery,
  });
}

export function useLeaderboard(season: number | null) {
  const { user, isLoading } = useCurrentUser();
  return useQuery({
    queryKey: warKeys.leaderboard(season, user?.username ?? ""),
    queryFn: () => fetchLeaderboard(season),
    enabled: !isLoading,
    staleTime: 60_000,
    retry: retryClanQuery,
  });
}

export function useClanWars(slug: string) {
  return useInfiniteQuery({
    queryKey: warKeys.history(slug),
    queryFn: ({ pageParam }) => fetchClanWars(slug, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor,
    staleTime: 60_000,
    retry: retryClanQuery,
  });
}
