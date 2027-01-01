import type { components } from "@/lib/api/schema";

/** What the server sends over the stream, by event name. */
export interface RealtimeEvents {
  "notification.created": { id: number; kind: string };
  "chat.message": components["schemas"]["ChatMessageOut"];
  "chat.deleted": { id: number; room_id: number };
  /** The viewer joined or left a clan. The stream still listens to the old one. */
  access_changed: Record<string, never>;
  /** A newer tab took this tab's place. */
  replaced: Record<string, never>;
  /** Sent while there is nothing else, so that a dead connection can be told from a quiet one. */
  ping: Record<string, never>;
}

export type RealtimeEventType = keyof RealtimeEvents;

export const REALTIME_EVENT_TYPES: RealtimeEventType[] = [
  "notification.created",
  "chat.message",
  "chat.deleted",
  "access_changed",
  "replaced",
  "ping",
];

/**
 * `live`: events arrive, or the connection dropped moments ago. `down`: it has been gone for a
 * minute. `replaced`: newer tabs took over. In the last two, features have to ask for themselves.
 */
export type RealtimeConnection = "live" | "down" | "replaced";
