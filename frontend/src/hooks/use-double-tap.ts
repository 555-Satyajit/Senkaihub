"use client";

import { useCallback, useEffect, useRef } from "react";

const DOUBLE_TAP_MS = 300;

/**
 * One click handler for mouse, touch, and keyboard that tells single from double taps.
 * A single tap fires after a short delay and is cancelled by a second tap, so a
 * double-tap never also triggers the single-tap action. Use with `touch-manipulation`
 * so mobile browsers don't swallow the second tap for zoom.
 */
export function useDoubleTap(onSingleTap: () => void, onDoubleTap: () => void) {
  const lastTapAt = useRef<number | null>(null);
  const singleTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(
    () => () => {
      if (singleTimer.current) clearTimeout(singleTimer.current);
    },
    [],
  );

  return useCallback(
    (event: React.MouseEvent) => {
      const now = event.timeStamp;
      if (lastTapAt.current !== null && now - lastTapAt.current < DOUBLE_TAP_MS) {
        if (singleTimer.current) clearTimeout(singleTimer.current);
        singleTimer.current = null;
        lastTapAt.current = null;
        onDoubleTap();
        return;
      }
      lastTapAt.current = now;
      if (singleTimer.current) clearTimeout(singleTimer.current);
      singleTimer.current = setTimeout(() => {
        singleTimer.current = null;
        lastTapAt.current = null;
        onSingleTap();
      }, DOUBLE_TAP_MS);
    },
    [onSingleTap, onDoubleTap],
  );
}
