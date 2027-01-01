import type { ChatMessage, ChatMessagePage, ChatQuote, ClanPerson } from "./clan";

/** A message of the viewer's own that the server hasn't confirmed yet. */
export interface OutgoingMessage {
  /** Made once per message. Trying again sends the same one, so the server can't store it twice. */
  clientId: string;
  author: ClanPerson;
  body: string;
  replyTo: ChatQuote | null;
  createdAt: string;
  /** Why it wasn't sent, or null while it is under way. */
  error: string | null;
}

/** What this tab knows of one room. */
export interface RoomLog {
  /** False until the newest page arrived. Events from before then are kept here already. */
  isLoaded: boolean;
  /** The server said that the viewer can't open the room. Nothing of it is kept. */
  isClosed: boolean;
  /** Sorted by id, each once, without gaps between the first and the last one. */
  messages: ChatMessage[];
  outgoing: OutgoingMessage[];
  /** Deleted messages stay deleted, also when an older copy of one arrives afterwards. */
  deletedIds: number[];
  hasOlder: boolean;
}

export const EMPTY_LOG: RoomLog = {
  isLoaded: false,
  isClosed: false,
  messages: [],
  outgoing: [],
  deletedIds: [],
  hasOlder: false,
};
export const CLOSED_LOG: RoomLog = { ...EMPTY_LOG, isClosed: true };

export const oldestId = (log: RoomLog) => log.messages[0]?.id ?? null;
export const newestId = (log: RoomLog) => log.messages.at(-1)?.id ?? null;

function hideDeleted(message: ChatMessage, deleted: Set<number>): ChatMessage {
  const quote = message.reply_to;
  const isQuoteDeleted = quote !== null && !quote.deleted && deleted.has(quote.id);
  const isDeleted = deleted.has(message.id) && (!message.deleted || message.body !== null);
  if (!isQuoteDeleted && !isDeleted) return message;
  return {
    ...message,
    ...(isDeleted && { deleted: true, body: null }),
    ...(isQuoteDeleted && { reply_to: { ...quote, deleted: true, body: null } }),
  };
}

/** Adds messages, from wherever and in whatever order they came. */
export function receiveMessages(log: RoomLog, incoming: ChatMessage[]): RoomLog {
  const byId = new Map(log.messages.map((message) => [message.id, message]));
  const deleted = new Set(log.deletedIds);
  for (const message of incoming) {
    byId.set(message.id, message);
    if (message.deleted) deleted.add(message.id);
  }
  const isArrived = (sent: OutgoingMessage) =>
    incoming.some(
      (message) =>
        message.client_id === sent.clientId && message.author.username === sent.author.username,
    );
  return {
    ...log,
    messages: [...byId.values()]
      .sort((a, b) => a.id - b.id)
      .map((message) => hideDeleted(message, deleted)),
    outgoing: log.outgoing.filter((sent) => !isArrived(sent)),
    deletedIds: [...deleted],
  };
}

export function deleteMessage(log: RoomLog, id: number): RoomLog {
  return receiveMessages({ ...log, deletedIds: [...new Set([...log.deletedIds, id])] }, []);
}

/** The newest page of a room that wasn't loaded, on top of events that came in meanwhile. */
export function receiveLatestPage(log: RoomLog | undefined, page: ChatMessagePage): RoomLog {
  const loaded = { ...(log ?? EMPTY_LOG), isLoaded: true, isClosed: false, hasOlder: page.has_more };
  return receiveMessages(loaded, page.items);
}

/** The page before `before`. Ignored when that no longer is the first message in the list. */
export function receiveOlderPage(log: RoomLog, before: number, page: ChatMessagePage): RoomLog {
  if (oldestId(log) !== before) return log;
  return receiveMessages({ ...log, hasOlder: page.has_more }, page.items);
}

/** Lets go of the oldest messages of a long conversation. They can be loaded again. */
export function trimMessages(log: RoomLog, keep: number): RoomLog {
  if (log.messages.length <= keep) return log;
  return { ...log, messages: log.messages.slice(-keep), hasOlder: true };
}

export function addOutgoing(log: RoomLog, message: OutgoingMessage): RoomLog {
  return { ...log, outgoing: [...log.outgoing, message] };
}

/** Does nothing when the message arrived after all, e.g. because only the answer got lost. */
export function setOutgoingError(log: RoomLog, clientId: string, error: string | null): RoomLog {
  return {
    ...log,
    outgoing: log.outgoing.map((sent) => (sent.clientId === clientId ? { ...sent, error } : sent)),
  };
}

export function dropOutgoing(log: RoomLog, clientId: string): RoomLog {
  return { ...log, outgoing: log.outgoing.filter((sent) => sent.clientId !== clientId) };
}
