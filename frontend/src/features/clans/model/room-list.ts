import type { ChatMessage, ChatRoom, ChatRooms, ClanRole, RoleTitles } from "./clan";
import { roleTitle } from "./clan-labels";

/** The server stops counting here. */
const UNREAD_MAX = 99;

export const ROOM_NAME_MAX = 30;
export const ROOM_DESCRIPTION_MAX = 160;

/** The rooms after a message arrived. One that was counted already changes nothing. */
export function withNewMessage(known: ChatRooms, message: ChatMessage, viewer: string): ChatRooms {
  return {
    ...known,
    rooms: known.rooms.map((room) => {
      if (room.id !== message.room_id) return room;
      if (room.last_message && room.last_message.id >= message.id) return room;
      const isOwn = message.author.username === viewer;
      return {
        ...room,
        last_message: message,
        unread_count: isOwn ? room.unread_count : Math.min(room.unread_count + 1, UNREAD_MAX),
      };
    }),
  };
}

export function withDeletedMessage(known: ChatRooms, messageId: number): ChatRooms {
  return {
    ...known,
    rooms: known.rooms.map((room) =>
      room.last_message?.id === messageId
        ? { ...room, last_message: { ...room.last_message, deleted: true, body: null } }
        : room,
    ),
  };
}

export function unreadLabel(count: number): string {
  return count >= UNREAD_MAX ? `${UNREAD_MAX}+` : String(count);
}

/** Who a room is for, or null when it is for the whole clan. */
export function roomAudience(minRole: ClanRole, titles: RoleTitles): string | null {
  if (minRole === "member") return null;
  const title = roleTitle(minRole, titles);
  return minRole === "leader" ? `${title} only` : `${title} and up`;
}

/** What the server will accept as a name, typed as people type: "War Room" is war-room. */
export function roomSlug(typed: string): string {
  return typed
    .toLowerCase()
    .replace(/[\s_]+/g, "-")
    .replace(/[^a-z0-9-]/g, "")
    .slice(0, ROOM_NAME_MAX);
}

/** The `?room=` of the page's address. */
export function parseRoomId(value: string | null): number | null {
  const id = Number(value);
  return value && Number.isSafeInteger(id) && id > 0 ? id : null;
}

export function roomHref(slug: string, room: Pick<ChatRoom, "id"> | null): string {
  return `/clan/${slug}?tab=chat${room ? `&room=${room.id}` : ""}`;
}
