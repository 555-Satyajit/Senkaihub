"use client";

import { useEffect, useRef } from "react";
import { sideOfKey } from "../model/ballot";
import type { BallotSide } from "../model/war";

/** Where the arrow keys already mean something else. */
const OWN_ARROWS = "input, textarea, select, [contenteditable], [role=tablist], [role=dialog], [role=listbox], [role=menu]";

/** Left and right arrows anywhere on the page move the focus to that side's button. */
export function useSideKeys() {
  const left = useRef<HTMLButtonElement>(null);
  const right = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const side = sideOfKey(event);
      if (!side || event.defaultPrevented) return;
      if (event.target instanceof Element && event.target.closest(OWN_ARROWS)) return;
      event.preventDefault();
      (side === "left" ? left : right).current?.focus();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, []);

  return { left, right } satisfies Record<BallotSide, unknown>;
}
