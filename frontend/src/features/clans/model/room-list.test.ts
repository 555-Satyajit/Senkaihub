import { describe, expect, it } from "vitest";
import type { ChatMessage, ChatRooms } from "./clan";
import { parseRoomId, roomSlug, withNewMessage } from "./room-list";

const message = (id: number, username = "mika"): ChatMessage => ({
  id,
  room_id: 1,
  client_id: `client-${id}`,
  author: { username, display_name: "", avatar_url: "" },
  body: "hi",
  reply_to: null,
  created_at: "2027-01-01T12:00:00Z",
  deleted: false,
});
const rooms = (unread: number): ChatRooms => ({
  muted_until: null,
  rooms: [
    {
      id: 1,
      name: "general",
      description: "",
      min_role: "member",
      is_main: true,
      unread_count: unread,
      last_message: message(5),
    },
  ],
});
const unread = (known: ChatRooms) => known.rooms[0].unread_count;

describe("withNewMessage", () => {
  it("counts a message of somebody else once", () => {
    const after = withNewMessage(rooms(0), message(6), "rin");
    expect(unread(after)).toBe(1);
    expect(unread(withNewMessage(after, message(6), "rin"))).toBe(1);
    expect(after.rooms[0].last_message?.id).toBe(6);
  });

  it("counts no message of the viewer's own, and stops at 99", () => {
    expect(unread(withNewMessage(rooms(0), message(6, "rin"), "rin"))).toBe(0);
    expect(unread(withNewMessage(rooms(99), message(6), "rin"))).toBe(99);
  });
});

it("turns a typed name into one the server accepts", () => {
  expect(roomSlug("War Room!")).toBe("war-room");
});

it("reads the room from the address", () => {
  expect([null, "", "x", "-1", "1.5", "7"].map(parseRoomId)).toEqual([null, null, null, null, null, 7]);
});
