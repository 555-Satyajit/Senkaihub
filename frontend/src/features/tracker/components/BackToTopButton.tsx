"use client";

import { useEffect, useState } from "react";
import { ArrowUp } from "lucide-react";

const SHOW_AFTER_PX = 420;

/** Floating red Back-to-Top button shown after scrolling down a long catalogue. */
export function BackToTopButton() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const onScroll = () => setVisible(window.scrollY > SHOW_AFTER_PX);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  if (!visible) return null;

  return (
    <button
      type="button"
      onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      aria-label="Back to top"
      className="fixed right-4 bottom-24 z-40 flex size-11 cursor-pointer items-center justify-center rounded-full text-primary-foreground shadow-lg shadow-primary/35 transition-transform hover:scale-105 active:scale-95 md:right-8 md:bottom-8"
      style={{ background: "var(--gradient-btn)" }}
    >
      <ArrowUp aria-hidden="true" className="size-5 stroke-[2.4]" />
    </button>
  );
}
