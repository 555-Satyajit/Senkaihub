import type { ChatMessage, ChatMessagePage } from "./clan";
import {
  EMPTY_LOG,
  newestId,
  oldestId,
  receiveLatestPage,
  receiveMessages,
  type RoomLog,
} from "./message-list";

export type PageRequest = { before?: number; after?: number };

/**
 * Loads a room, or brings it up to date: everything newer than the last known message, then the
 * loaded messages once more. That second part finds messages deleted meanwhile, and ones whose
 * event got lost between two that arrived.
 *
 * `read` gives the list as it is at that moment, because events go on arriving while this asks.
 */
export async function syncRoom(
  read: () => RoomLog | undefined,
  fetchPage: (request: PageRequest) => Promise<ChatMessagePage>,
): Promise<RoomLog> {
  const start = read();
  const oldest = start ? oldestId(start) : null;
  const newest = start ? newestId(start) : null;
  if (!start?.isLoaded || oldest === null || newest === null) {
    const latest = await fetchPage({});
    return receiveLatestPage(read(), latest);
  }

  const found: ChatMessage[] = [];
  let after = newest;
  for (let hasMore = true; hasMore; ) {
    const page = await fetchPage({ after });
    found.push(...page.items);
    after = page.items.at(-1)?.id ?? after;
    hasMore = page.has_more && page.items.length > 0;
  }
  let before = newest + 1;
  for (let hasMore = true; hasMore; ) {
    const page = await fetchPage({ before });
    found.push(...page.items);
    before = page.items[0]?.id ?? 0;
    hasMore = page.has_more && page.items.length > 0 && (before > oldest || !start.hasOlder);
  }
  return receiveMessages(read() ?? { ...EMPTY_LOG, isLoaded: true }, found);
}
