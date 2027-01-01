"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { retryClanQuery } from "@/features/clans";
import { useRealtimeEvent } from "@/features/realtime";
import { fetchWarFront } from "../api/wars-api";
import { nextChangeAt, pollDelay, serverTime } from "../model/war-clock";
import { useNow } from "./use-now";
import { warKeys } from "./war-keys";

/** This week's war. Asks again when a phase ends, and then until the server has moved on. */
export function useWarFront() {
  const queryClient = useQueryClient();
  const { user, isLoading } = useCurrentUser();
  const query = useQuery({
    queryKey: warKeys.front(user?.username ?? ""),
    queryFn: fetchWarFront,
    enabled: !isLoading,
    staleTime: 15_000,
    retry: retryClanQuery,
    refetchInterval: ({ state }) => pollDelay(state.data, state.dataUpdatedAt, Date.now()),
  });
  // Matched, cancelled, published: the war just changed.
  useRealtimeEvent("notification.created", ({ kind }) => {
    if (kind.startsWith("war_")) void queryClient.invalidateQueries({ queryKey: warKeys.all });
  });
  return query;
}

/**
 * The time left until the next change, by the server's clock. Null until the page's own clock
 * runs, and 0 while the server still has to catch up.
 */
export function useTimeLeft({
  data,
  dataUpdatedAt,
}: Pick<ReturnType<typeof useWarFront>, "data" | "dataUpdatedAt">): number | null {
  const now = useNow();
  if (!data || now === 0) return null;
  const current = serverTime(data.schedule.server_time, dataUpdatedAt, now);
  return Math.max(0, nextChangeAt(data) - current);
}
