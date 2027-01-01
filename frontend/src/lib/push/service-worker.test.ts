import { readFileSync } from "node:fs";
import { beforeEach, expect, it, vi } from "vitest";

const ORIGIN = "https://senkai.test";
const source = readFileSync(new URL("../../../public/sw.js", import.meta.url), "utf8");

type Listener = (event: Record<string, unknown>) => void;

let listeners: Record<string, Listener>;
let tabs: { url: string; focus: () => Promise<unknown>; navigate: (url: string) => Promise<void> }[];
const showNotification = vi.fn();
const openWindow = vi.fn();
const navigate = vi.fn();

beforeEach(() => {
  vi.clearAllMocks();
  listeners = {};
  tabs = [];
  const self = {
    location: { origin: ORIGIN },
    registration: { showNotification },
    clients: { matchAll: async () => tabs, openWindow },
    addEventListener: (type: string, listener: Listener) => (listeners[type] = listener),
  };
  new Function("self", source)(self);
});

async function send(type: string, event: Record<string, unknown>) {
  let work: unknown;
  listeners[type]({ ...event, waitUntil: (promise: unknown) => (work = promise) });
  await work;
}

const push = (text: string) => send("push", { data: { json: () => JSON.parse(text) } });
const click = (data: unknown) =>
  send("notificationclick", { notification: { close: vi.fn(), data } });
const openTab = (path: string) => {
  const tab = { url: `${ORIGIN}${path}`, navigate, focus: async () => tab };
  tabs.push(tab);
};

it("shows what the server sent", async () => {
  await push('{"id":3,"title":"Aki","body":"replied","url":"/post/p1","tag":"p1"}');
  expect(showNotification).toHaveBeenCalledWith(
    "Aki",
    expect.objectContaining({
      body: "replied",
      tag: "p1",
      renotify: true,
      data: { url: "/post/p1", id: 3 },
    }),
  );
});

it.each(["not json", "null", "{}", '{"title":5}'])("still shows a popup for %s", async (text) => {
  await push(text);
  expect(showNotification).toHaveBeenCalledWith("SenkaiHub", expect.anything());
});

it("still shows a popup without any data", async () => {
  await send("push", { data: null });
  expect(showNotification).toHaveBeenCalledWith("SenkaiHub", expect.anything());
});

it.each([
  ["/clan/a?tab=wars", "/clan/a?tab=wars&notification=3"],
  [null, "/notifications?notification=3"],
  ["https://evil.test/post/p1", "/notifications?notification=3"],
  ["//evil.test", "/notifications?notification=3"],
  ["javascript:alert(1)", "/notifications?notification=3"],
])("opens %s as a page of the site", async (url, opened) => {
  await click({ url, id: 3 });
  expect(openWindow).toHaveBeenCalledWith(`${ORIGIN}${opened}`);
});

it("uses an open tab, but not one where a post is being written", async () => {
  openTab("/create-post");
  await click({ url: "/post/p1", id: 3 });
  expect(openWindow).toHaveBeenCalledOnce();
  openTab("/feed");
  await click({ url: "/post/p1", id: 3 });
  expect(navigate).toHaveBeenCalledWith(`${ORIGIN}/post/p1?notification=3`);
  expect(openWindow).toHaveBeenCalledOnce();
});
