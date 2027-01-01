"use client";

import { useEffect, useEffectEvent, useLayoutEffect, useRef, useState } from "react";
import { newestId, type RoomLog } from "../model/message-list";

const NEAR_BOTTOM_PX = 40;
const NEAR_TOP_PX = 150;

interface ChatScrollOptions {
  log: RoomLog;
  onNearTop: () => void;
  onBottom: () => void;
}

/**
 * Stays at the newest message while the reader is there. Otherwise nothing they look at moves:
 * not when older messages load above it, and not when new ones arrive below.
 */
export function useChatScroll({ log, onNearTop, onBottom }: ChatScrollOptions) {
  const listRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const isPinned = useRef(true);
  /** The first message and where it was, to see how far it moved. */
  const first = useRef<{ id: string; top: number } | null>(null);
  /** The newest message at the time the reader scrolled up, or null while they are at the end. */
  const [leftAt, setLeftAt] = useState<number | null>(null);
  /** False while the room is hidden, as on a phone that shows the list of rooms. */
  const [isShown, setIsShown] = useState(false);

  const settle = () => {
    const list = listRef.current;
    if (!list) return;
    if (isPinned.current) {
      list.scrollTop = list.scrollHeight;
    } else if (first.current) {
      const same = list.querySelector<HTMLElement>(`[data-message-id="${first.current.id}"]`);
      if (same) list.scrollTop += same.offsetTop - first.current.top;
    }
    const top = list.querySelector<HTMLElement>("[data-message-id]");
    first.current = top && { id: top.dataset.messageId ?? "", top: top.offsetTop };
  };
  useLayoutEffect(settle, [log]);

  const onResize = useEffectEvent(() => {
    setIsShown((listRef.current?.clientHeight ?? 0) > 0);
    settle();
  });
  useEffect(() => {
    const observer = new ResizeObserver(() => onResize());
    if (listRef.current) observer.observe(listRef.current);
    if (contentRef.current) observer.observe(contentRef.current);
    return () => observer.disconnect();
  }, []);

  const onScroll = () => {
    const list = listRef.current;
    if (!list || list.clientHeight === 0) return;
    isPinned.current = list.scrollHeight - list.scrollTop - list.clientHeight < NEAR_BOTTOM_PX;
    if (isPinned.current) {
      setLeftAt(null);
      onBottom();
    } else {
      setLeftAt((known) => known ?? newestId(log) ?? 0);
      if (list.scrollTop < NEAR_TOP_PX) onNearTop();
    }
  };

  const scrollToNewest = () => {
    isPinned.current = true;
    setLeftAt(null);
    settle();
  };

  return {
    listRef,
    contentRef,
    onScroll,
    scrollToNewest,
    /** The reader can see the newest message. */
    isAtNewest: isShown && leftAt === null,
    newCount: leftAt === null ? 0 : log.messages.filter(({ id }) => id > leftAt).length,
  };
}
