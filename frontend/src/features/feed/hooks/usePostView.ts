"use client";

import { useEffect, useRef } from "react";
import { recordPostView } from "../api/feed-api";

const MIN_VISIBLE_RATIO = 0.5;
const DWELL_MS = 1000;

/**
 * Records one view once the post has been at least half visible for a second.
 * Pass `null` to disable tracking (e.g. preview/sample posts).
 */
export function usePostView(postId: string | null) {
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || !postId || typeof IntersectionObserver === "undefined") return;

    let tracked = false;
    let timer: ReturnType<typeof setTimeout> | null = null;
    const clearTimer = () => {
      if (timer) clearTimeout(timer);
      timer = null;
    };

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (tracked || !entry) return;
        if (entry.intersectionRatio >= MIN_VISIBLE_RATIO) {
          if (timer) return; // already counting down; don't stack timers
          timer = setTimeout(() => {
            timer = null;
            tracked = true;
            observer.disconnect();
            void recordPostView(postId);
          }, DWELL_MS);
        } else {
          clearTimer();
        }
      },
      { threshold: [0, MIN_VISIBLE_RATIO, 1] },
    );

    observer.observe(el);
    return () => {
      observer.disconnect();
      clearTimer();
    };
  }, [postId]);

  return ref;
}
