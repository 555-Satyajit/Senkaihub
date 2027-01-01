"use client";

import { useRef, type ReactNode } from "react";
import { useKeyboardInset } from "../hooks/use-keyboard-inset";

interface ChatRoomPanelProps {
  /** On a phone the panel covers the page, once a room was chosen. */
  isOpenOnPhone: boolean;
  children: ReactNode;
}

/** The open room: next to the list, or on a phone in its place. */
export function ChatRoomPanel({ isOpenOnPhone, children }: ChatRoomPanelProps) {
  const ref = useRef<HTMLDivElement>(null);
  useKeyboardInset(ref);
  return (
    <div
      ref={ref}
      className={`flex min-w-0 flex-1 flex-col gap-2 max-md:fixed max-md:inset-0 max-md:z-50 max-md:bg-background max-md:px-3 max-md:pt-[calc(0.5rem+env(safe-area-inset-top))] max-md:pb-[calc(0.5rem+env(safe-area-inset-bottom))] ${
        isOpenOnPhone ? "" : "max-md:hidden"
      }`}
    >
      {children}
    </div>
  );
}
