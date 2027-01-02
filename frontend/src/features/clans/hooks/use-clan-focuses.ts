"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchClanFocuses } from "../api/clans-api";
import type { ClanFocus } from "../model/clan";
import { clanKeys } from "./clan-keys";
import { retryClanQuery } from "./use-clans";

export interface ClanFocusList {
  focuses: ClanFocus[];
  isLoading: boolean;
  isError: boolean;
  retry: () => void;
}

/** The focus tags the admins set up. */
export function useClanFocuses(): ClanFocusList {
  const query = useQuery({
    queryKey: clanKeys.focuses,
    queryFn: fetchClanFocuses,
    staleTime: 5 * 60_000,
    retry: retryClanQuery,
  });
  return {
    focuses: query.data ?? [],
    isLoading: query.isPending,
    isError: !query.data && query.isError,
    retry: () => void query.refetch(),
  };
}
