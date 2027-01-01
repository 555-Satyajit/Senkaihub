import { describe, expect, it } from "vitest";
import type { ChatMessage, ChatMessagePage } from "./clan";
import { groupMessages } from "./message-groups";
import {
  addOutgoing,
  deleteMessage,
  EMPTY_LOG,
  receiveLatestPage,
  receiveMessages,
  receiveOlderPage,
  setOutgoingError,
  trimMessages,
  type OutgoingMessage,
  type RoomLog,
} from "./message-list";
import { syncRoom, type PageRequest } from "./room-sync";

const person = (username: string) => ({ username, display_name: "", avatar_url: "" });

const message = (id: number, extra: Partial<ChatMessage> = {}): ChatMessage => ({
  id,
  room_id: 1,
  client_id: `client-${id}`,
  author: person("mika"),
  body: `text ${id}`,
  reply_to: null,
  created_at: new Date(Date.UTC(2027, 0, 1, 12, 0, id)).toISOString(),
  deleted: false,
  ...extra,
});
const range = (from: number, to: number) =>
  Array.from({ length: to - from + 1 }, (_, index) => message(from + index));
const ids = (log: RoomLog) => log.messages.map(({ id }) => id);
const loaded = (messages: ChatMessage[], hasOlder = false) =>
  receiveLatestPage(undefined, { items: messages, has_more: hasOlder });

const outgoing = (clientId: string): OutgoingMessage => ({
  clientId,
  author: person("rin"),
  body: "hello",
  replyTo: null,
  createdAt: "2027-01-01T12:00:00Z",
  error: null,
});

/** Answers pages as the server does, from messages that can change in between. */
function room(messages: ChatMessage[], size = 50) {
  const requests: PageRequest[] = [];
  const state = { messages, requests };
  const fetchPage = async ({ before, after }: PageRequest): Promise<ChatMessagePage> => {
    requests.push({ before, after });
    const fitting = state.messages.filter(
      ({ id }) => (before === undefined || id < before) && (after === undefined || id > after),
    );
    return {
      items: after === undefined ? fitting.slice(-size) : fitting.slice(0, size),
      has_more: fitting.length > size,
    };
  };
  return { state, fetchPage };
}

describe("receiving messages", () => {
  it("sorts by id and shows each message once, in whatever order they come", () => {
    let log = loaded([message(3), message(1)]);
    for (const id of [5, 2, 5, 3, 4]) log = receiveMessages(log, [message(id)]);
    expect(ids(log)).toEqual([1, 2, 3, 4, 5]);
  });

  it("replaces a message being sent by the server's copy, from either side", () => {
    const sending = addOutgoing(loaded([message(1)]), outgoing("abc"));
    const mine = message(2, { client_id: "abc", author: person("rin") });
    const fromStream = receiveMessages(sending, [mine]);
    expect(fromStream.outgoing).toEqual([]);
    expect(ids(receiveMessages(fromStream, [mine]))).toEqual([1, 2]);
  });

  it("doesn't take somebody else's message for the one being sent", () => {
    const sending = addOutgoing(loaded([]), outgoing("abc"));
    expect(receiveMessages(sending, [message(2, { client_id: "abc" })]).outgoing).toHaveLength(1);
  });

  it("ignores a failed answer for a message that arrived after all", () => {
    const sending = addOutgoing(loaded([]), outgoing("abc"));
    const arrived = receiveMessages(sending, [
      message(1, { client_id: "abc", author: person("rin") }),
    ]);
    expect(setOutgoingError(arrived, "abc", "No answer")).toEqual(arrived);
    expect(setOutgoingError(sending, "abc", "No answer").outgoing[0].error).toBe("No answer");
  });
});

describe("deleted messages", () => {
  const quote = { id: 1, author: person("mika"), body: "text 1", deleted: false };

  it("loses the text, in quotes too", () => {
    const log = deleteMessage(loaded([message(1), message(2, { reply_to: quote })]), 1);
    expect(log.messages[0]).toMatchObject({ deleted: true, body: null });
    expect(log.messages[1].reply_to).toMatchObject({ deleted: true, body: null });
  });

  it("stays deleted when an older copy arrives later", () => {
    const log = deleteMessage(loaded([]), 1);
    const late = receiveMessages(log, [message(1), message(2, { reply_to: quote })]);
    expect(JSON.stringify(late)).not.toContain("text 1");
  });
});

describe("older messages", () => {
  it("go in front", () => {
    const log = loaded(range(51, 100), true);
    const more = receiveOlderPage(log, 51, { items: range(1, 50), has_more: false });
    expect(ids(more)).toEqual(ids(loaded(range(1, 100))));
    expect(more.hasOlder).toBe(false);
  });

  it("are ignored when the list was shortened meanwhile, which would leave a gap", () => {
    const log = trimMessages(loaded(range(51, 300), true), 200);
    expect(ids(log)[0]).toBe(101);
    expect(receiveOlderPage(log, 51, { items: range(1, 50), has_more: false })).toBe(log);
  });
});

describe("catching up", () => {
  it("loads the newest page first", async () => {
    const { fetchPage } = room(range(1, 120));
    const log = await syncRoom(() => undefined, fetchPage);
    expect(ids(log)).toEqual(ids(loaded(range(71, 120))));
    expect(log.hasOlder).toBe(true);
  });

  it("finds all 60 missed messages, once and in order", async () => {
    const { state, fetchPage } = room(range(1, 110));
    const log = await syncRoom(() => loaded(range(1, 50)), fetchPage);
    expect(ids(log)).toEqual(ids(loaded(range(1, 110))));
    expect(state.requests.slice(0, 2)).toEqual([{ after: 50 }, { after: 100 }]);
  });

  it("finds what was lost between two events that did arrive", async () => {
    const { fetchPage } = room(range(1, 90));
    const log = receiveMessages(loaded(range(1, 60)), [message(75), message(90)]);
    expect(ids(await syncRoom(() => log, fetchPage))).toEqual(ids(loaded(range(1, 90))));
  });

  it("finds messages that were deleted meanwhile, as far back as is loaded", async () => {
    const before = range(1, 200);
    const now = before.map((old) => (old.id === 90 ? { ...old, deleted: true, body: null } : old));
    const log = await syncRoom(() => loaded(before.slice(50), true), room(now).fetchPage);
    expect(log.messages.find(({ id }) => id === 90)?.body).toBeNull();
  });

  it("keeps what happened while it was asking", async () => {
    const { fetchPage } = room(range(1, 60));
    let log = loaded(range(1, 50));
    const result = syncRoom(() => log, fetchPage);
    log = addOutgoing(deleteMessage(receiveMessages(log, [message(61)]), 55), outgoing("abc"));
    const synced = await result;
    expect(ids(synced)).toEqual(ids(loaded(range(1, 61))));
    expect(synced.messages.find(({ id }) => id === 55)?.body).toBeNull();
    expect(synced.outgoing).toHaveLength(1);
  });

  it("keeps an event that came before the first page", async () => {
    const early = receiveMessages(EMPTY_LOG, [message(51)]);
    const log = await syncRoom(() => early, room(range(1, 50)).fetchPage);
    expect(log.isLoaded).toBe(true);
    expect(ids(log)).toEqual(ids(loaded(range(1, 51))));
  });
});

describe("groupMessages", () => {
  const at = (iso: string) => ({ created_at: iso });

  it("groups by person, by day, and after a long pause", () => {
    const log = loaded([
      message(1, at("2027-01-01T12:00:00Z")),
      message(2, at("2027-01-01T12:01:00Z")),
      message(3, { ...at("2027-01-01T12:02:00Z"), author: person("rin") }),
      message(4, { ...at("2027-01-01T13:00:00Z"), author: person("rin") }),
      message(5, { ...at("2027-01-03T13:00:00Z"), author: person("rin") }),
    ]);
    const groups = groupMessages(log);
    expect(groups.map(({ entries }) => entries.length)).toEqual([2, 1, 1, 1]);
    expect(groups.map(({ day }) => day !== null)).toEqual([true, false, false, true]);
  });

  it("keeps the key of a message when the server confirms it", () => {
    const sending = addOutgoing(loaded([]), outgoing("abc"));
    const sent = receiveMessages(sending, [
      message(9, { client_id: "abc", author: person("rin") }),
    ]);
    expect(groupMessages(sent)[0].entries[0].key).toBe(groupMessages(sending)[0].entries[0].key);
  });
});
