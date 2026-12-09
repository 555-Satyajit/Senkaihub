"use client";

import { useEffect, useRef } from "react";
import { recordPostView } from "../api/feed-api";

export function usePostView(postId: string) {
  const ref = useRef<HTMLDivElement | null>(null);
  const trackedRef = useRef(false);

  useEffect(() => {
    trackedRef.current = false;
    const el = ref.current;
    if (!el || !postId || typeof IntersectionObserver === "undefined") return;

    let timer: ReturnType<typeof setTimeout> | null = null;
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        if (entry?.isIntersecting && !trackedRef.current) {
          timer = setTimeout(() => {
            if (!trackedRef.current) {
              trackedRef.current = true;
              recordPostView(postId);
            }
          }, 1000);
        } else if (timer) {
          clearTimeout(timer);
          timer = null;
        }
      },
      { threshold: 0.5 },
    );

    observer.observe(el);
    return () => {
      observer.disconnect();
      if (timer) clearTimeout(timer);
    };
  }, [postId]);

  return ref;
}
