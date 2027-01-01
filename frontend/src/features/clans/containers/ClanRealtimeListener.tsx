"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRealtimeCatchUp, useRealtimeEvent } from "@/features/realtime";
import { useCoalesced } from "@/hooks/use-coalesced";
import { clanKeys } from "../hooks/clan-keys";

const REFRESH_AFTER_MS = 300;
/** Notifications about the viewer's own place in a clan. */
const PLACE_CHANGED = new Set(["clan_role_changed", "clan_leader_changed"]);

/**
 * Keeps clan pages right when the viewer's place in a clan changes. It is on every page, because a
 * chat they left must not stay in memory for the next visit either.
 */
export function ClanRealtimeListener() {
  const queryClient = useQueryClient();

  /** An open chat asks again and says so itself when it closed. One in the background just goes. */
  const check = () => {
    const isChatOpen =
      queryClient.getQueryCache().findAll({ queryKey: clanKeys.allChatRooms, type: "active" })
        .length > 0;
    if (!isChatOpen) {
      queryClient.removeQueries({ queryKey: clanKeys.allChatRooms });
      queryClient.removeQueries({ queryKey: clanKeys.allChatMessages });
    }
    void queryClient.invalidateQueries({ queryKey: clanKeys.all });
  };
  const checkSoon = useCoalesced(check, REFRESH_AFTER_MS);

  useRealtimeEvent("access_changed", check);
  useRealtimeEvent("notification.created", ({ kind }) => {
    if (PLACE_CHANGED.has(kind)) checkSoon();
  });
  useRealtimeCatchUp(({ isFirst }) => {
    if (!isFirst) checkSoon();
  });
  return null;
}
