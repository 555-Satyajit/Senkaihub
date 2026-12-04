"use client";

import { useQuery } from "@tanstack/react-query";
import { useIsHydrated } from "@/hooks/use-is-hydrated";
import { fetchCurrentUser } from "../api/auth-api";

export const currentUserKey = ["auth", "me"] as const;

export function useCurrentUser() {
  const query = useQuery({
    queryKey: currentUserKey,
    queryFn: fetchCurrentUser,
    staleTime: 5 * 60_000,
    retry: false,
  });
  // The server never knows the session. A boundary that hydrates late can find the user
  // already cached, so report "loading" until hydration ends to match the server HTML.
  const hydrated = useIsHydrated();

  return {
    user: hydrated ? (query.data ?? null) : null,
    isLoading: !hydrated || query.isPending,
    isError: hydrated && query.isError,
    refetch: query.refetch,
  };
}
