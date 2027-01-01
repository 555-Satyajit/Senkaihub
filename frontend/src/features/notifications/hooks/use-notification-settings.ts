"use client";

import { useEffect } from "react";
import { useMutation, useMutationState, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchNotificationSettings, saveNotificationSettings } from "../api/settings-api";
import { withChange, type SettingsChange, type ShownSettings } from "../model/notification-settings";
import { useReader } from "./use-notifications";

/** Clocks that are set automatically still differ by a little. */
const PAUSE_END_MARGIN_MS = 1000;

/** Apart from the lists, which are asked for again with every new notification. */
const settingsKey = (username: string) => ["notification-settings", username] as const;

/** The saved settings with the changes that are still on their way, so a failed one goes back. */
export function useNotificationSettings() {
  const { username, isAsked } = useReader();
  const query = useQuery({
    queryKey: settingsKey(username),
    queryFn: fetchNotificationSettings,
    enabled: isAsked,
    refetchOnWindowFocus: true, // another tab or device may have changed them
  });
  const changes = useMutationState({
    filters: { mutationKey: settingsKey(username), status: "pending" },
    select: (mutation) => mutation.state.variables as SettingsChange,
  });
  return {
    settings: query.data && changes.reduce<ShownSettings>(withChange, query.data),
    isError: !query.data && query.isError,
    retry: () => void query.refetch(),
  };
}

/**
 * Asks for the settings again when a pause should be over. Only the server knows whether it is:
 * this device's clock may be wrong. Asks once for each end, so a clock that is ahead can't make it
 * ask over and over; coming back to the page asks again.
 */
export function usePauseEndCheck(until: string | null) {
  const queryClient = useQueryClient();
  const { username } = useReader();

  useEffect(() => {
    if (!until) return;
    const remaining = Math.max(0, Date.parse(until) - Date.now());
    const timer = setTimeout(
      () => void queryClient.invalidateQueries({ queryKey: settingsKey(username) }),
      remaining + PAUSE_END_MARGIN_MS,
    );
    return () => clearTimeout(timer);
  }, [until, username, queryClient]);
}

export function useSaveNotificationSettings(onError: () => void) {
  const queryClient = useQueryClient();
  const { username } = useReader();
  const queryKey = settingsKey(username);
  const { mutate } = useMutation({
    mutationKey: queryKey,
    mutationFn: saveNotificationSettings,
    scope: { id: "notification-settings" }, // one after the other, so the last one wins
    networkMode: "always", // offline it fails at once, instead of waiting without a word
    onSuccess: async (saved) => {
      // One asked for before this was saved would bring the old settings back.
      await queryClient.cancelQueries({ queryKey });
      queryClient.setQueryData(queryKey, saved);
    },
    onError: () => {
      onError();
      // It may have been saved, and only the answer lost.
      void queryClient.invalidateQueries({ queryKey });
    },
  });
  return mutate;
}
