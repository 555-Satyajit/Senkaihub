"use client";

import { useEffect, useEffectEvent } from "react";

const SOONEST_MS = 2_000;

/** Asks the server again once a mute should be over. It decides, whatever this clock says. */
export function useMuteEnd(mutedUntil: string | null, refresh: () => void) {
  const onEnd = useEffectEvent(refresh);
  useEffect(() => {
    if (!mutedUntil) return;
    const wait = Math.max(Date.parse(mutedUntil) - Date.now() + 1_000, SOONEST_MS);
    const timer = setTimeout(() => onEnd(), wait);
    return () => clearTimeout(timer);
  }, [mutedUntil]);
}
