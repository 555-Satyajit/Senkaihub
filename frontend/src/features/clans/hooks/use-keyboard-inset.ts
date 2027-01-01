"use client";

import { useEffect, type RefObject } from "react";

/**
 * Keeps a full-screen panel above the on-screen keyboard. Chrome shrinks the page for the keyboard
 * (`interactiveWidget` in the root layout); Safari only moves it, which would hide the input or the
 * top of the panel. Does nothing while the panel is part of the page.
 */
export function useKeyboardInset(ref: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const viewport = window.visualViewport;
    const panel = ref.current;
    if (!viewport || !panel) return;
    const fit = () => {
      const isCovered =
        getComputedStyle(panel).position === "fixed" &&
        viewport.scale === 1 &&
        window.innerHeight - viewport.height > 1;
      panel.style.height = isCovered ? `${viewport.height}px` : "";
      panel.style.top = isCovered ? `${viewport.offsetTop}px` : "";
      panel.style.bottom = isCovered ? "auto" : "";
    };
    fit();
    viewport.addEventListener("resize", fit);
    viewport.addEventListener("scroll", fit);
    return () => {
      viewport.removeEventListener("resize", fit);
      viewport.removeEventListener("scroll", fit);
    };
  }, [ref]);
}
