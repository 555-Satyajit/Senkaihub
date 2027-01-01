"use client";

import { useCallback, useEffect, useEffectEvent, useRef } from "react";

/** Calls `action` once, `delayMs` after the first of any number of calls. */
export function useCoalesced(action: () => void, delayMs: number): () => void {
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const due = useRef<() => void>(() => {});
  const run = useEffectEvent(action);

  useEffect(() => {
    due.current = () => {
      timer.current = null;
      run();
    };
    return () => {
      if (timer.current) clearTimeout(timer.current);
      timer.current = null;
    };
  }, []);

  return useCallback(() => {
    timer.current ??= setTimeout(() => due.current(), delayMs);
  }, [delayMs]);
}
