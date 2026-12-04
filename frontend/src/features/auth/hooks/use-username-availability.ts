"use client";

import { useQuery } from "@tanstack/react-query";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { checkUsernameAvailability } from "../api/auth-api";
import { isUsernameWellFormed } from "../model/onboarding-schema";
import { describeAvailability } from "../model/username-availability";

const DEBOUNCE_MS = 400;

/** Live "is this handle free?" check while the user types, debounced to spare the API. */
export function useUsernameAvailability(username: string) {
  const trimmed = username.trim();
  const debounced = useDebouncedValue(trimmed, DEBOUNCE_MS);
  const wellFormed = isUsernameWellFormed(trimmed);

  const query = useQuery({
    queryKey: ["auth", "username-availability", debounced.toLowerCase()],
    queryFn: ({ signal }) => checkUsernameAvailability(debounced, signal),
    enabled: isUsernameWellFormed(debounced),
    staleTime: 30_000,
    retry: false,
  });

  return describeAvailability({
    wellFormed,
    pending: trimmed !== debounced || query.isFetching,
    isError: query.isError,
    result: query.data,
  });
}
