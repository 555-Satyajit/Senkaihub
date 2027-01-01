import type { ChatMessage, ChatQuote, ClanPerson } from "./clan";
import type { OutgoingMessage, RoomLog } from "./message-list";

export type ChatEntry =
  | { key: string; author: ClanPerson; at: string; quote: ChatQuote | null; message: ChatMessage }
  | { key: string; author: ClanPerson; at: string; quote: ChatQuote | null; outgoing: OutgoingMessage };

/** Messages in a row by one person, on one day. */
export interface MessageGroup {
  key: string;
  author: ClanPerson;
  at: string;
  /** Set for the first group of a day. */
  day: string | null;
  entries: ChatEntry[];
}

/** After a pause this long, the name and time are shown again. */
const PAUSE_MS = 10 * 60_000;

const DAY = new Intl.DateTimeFormat("en", { weekday: "long", month: "long", day: "numeric" });
const TIME = new Intl.DateTimeFormat("en", { hour: "numeric", minute: "2-digit" });

export const messageTime = (iso: string) => TIME.format(new Date(iso));

/** The key stays the same when the server's copy replaces the one being sent. */
function entriesOf(log: RoomLog): ChatEntry[] {
  return [
    ...log.messages.map((message) => ({
      key: `${message.author.username}:${message.client_id}`,
      author: message.author,
      at: message.created_at,
      quote: message.reply_to,
      message,
    })),
    ...log.outgoing.map((outgoing) => ({
      key: `${outgoing.author.username}:${outgoing.clientId}`,
      author: outgoing.author,
      at: outgoing.createdAt,
      quote: outgoing.replyTo,
      outgoing,
    })),
  ];
}

export function groupMessages(log: RoomLog): MessageGroup[] {
  const groups: MessageGroup[] = [];
  let lastDay = "";
  let lastAt = 0;
  for (const entry of entriesOf(log)) {
    const day = DAY.format(new Date(entry.at));
    const at = Date.parse(entry.at);
    const group = groups.at(-1);
    if (
      group &&
      day === lastDay &&
      group.author.username === entry.author.username &&
      at - lastAt < PAUSE_MS
    ) {
      group.entries.push(entry);
    } else {
      groups.push({
        key: entry.key,
        author: entry.author,
        at: entry.at,
        day: day === lastDay ? null : day,
        entries: [entry],
      });
    }
    lastDay = day;
    lastAt = at;
  }
  return groups;
}
