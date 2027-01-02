"use client";

import { useEffect, useRef, useState } from "react";
import { displayName } from "../model/clan-labels";
import { newestId, type RoomLog } from "../model/message-list";

/** Long enough that a burst is one sentence, not many. */
const ANNOUNCE_AFTER_MS = 1_000;

/** What a screen reader should say about messages that others just sent. Not what somebody wrote
 * whom the viewer `blocked`. */
export function useMessageAnnouncer(
  log: RoomLog,
  viewer: string,
  blocked: ReadonlySet<string>,
): string {
  const announcedId = useRef<number | null>(null);
  const [text, setText] = useState("");

  useEffect(() => {
    if (!log.isLoaded) return;
    const newest = newestId(log) ?? 0;
    // What was there when the room opened is simply read.
    if (announcedId.current === null) {
      announcedId.current = newest;
      return;
    }
    const timer = setTimeout(() => {
      const since = announcedId.current ?? newest;
      const arrived = log.messages.filter(
        ({ id, author, deleted }) =>
          id > since &&
          author.username !== viewer &&
          !blocked.has(author.username) &&
          !deleted,
      );
      announcedId.current = Math.max(since, newest);
      const [message] = arrived;
      if (!message) return;
      setText(
        arrived.length === 1
          ? `${displayName(message.author)}: ${message.body}`
          : `${arrived.length} new messages`,
      );
    }, ANNOUNCE_AFTER_MS);
    return () => clearTimeout(timer);
  }, [log, viewer, blocked]);

  return text;
}
