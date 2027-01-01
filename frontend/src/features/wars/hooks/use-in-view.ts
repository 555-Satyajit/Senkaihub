"use client";

import { useCallback, useState } from "react";

/** Whether an element can be seen. True until the browser has looked, so that nothing flashes. */
export function useInView() {
  const [isInView, setIsInView] = useState(true);
  const ref = useCallback((element: HTMLElement | null) => {
    if (!element) return;
    const observer = new IntersectionObserver(([entry]) => setIsInView(entry.isIntersecting));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return { ref, isInView };
}
