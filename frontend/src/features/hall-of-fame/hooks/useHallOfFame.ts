"use client";

import { useQuery } from "@tanstack/react-query";
import { ApiRequestError } from "@/lib/api/errors";
import { fetchHallOfFame, type HallOfFameParams } from "../api/apex-api";
import { apexKeys } from "./apex-keys";

/** One closed period's winners; the latest closed period when `periodKey` is left out. */
export function useHallOfFame({
  periodType = "weekly",
  periodKey,
  scope = "all",
}: HallOfFameParams = {}) {
  const { data, error, isPending, refetch } = useQuery({
    queryKey: apexKeys.hallOfFame(periodType, periodKey, scope),
    queryFn: () => fetchHallOfFame({ periodType, periodKey, scope }),
    staleTime: 60_000,
  });
  return {
    data,
    isLoading: isPending,
    error: data ? null : (error?.message ?? null),
    /** The API's error code, e.g. "period_not_closed". */
    errorCode: !data && error instanceof ApiRequestError ? (error.body?.code ?? null) : null,
    retry: () => void refetch(),
  };
}
