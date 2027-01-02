// @vitest-environment happy-dom
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, expect, it, vi } from "vitest";
import { QueryProvider } from "@/providers/query-provider";
import { useUnreadCount } from "../hooks/use-notifications";
import type { AppNotification } from "../model/notification";
import { NotificationsContainer } from "./NotificationsContainer";

/** What the server has for the reader; a test adds to it. */
const server = vi.hoisted(() => {
  const state = { items: [] as unknown[], hasPushFlag: true, hasPushKeys: false };
  // Hoisted, because the API client takes `fetch` when its module loads.
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const { pathname } = new URL(input instanceof Request ? input.url : String(input));
    const answers: Record<string, unknown> = {
      "/api/flags/": {
        flags: { notifications: true, "notifications.push": state.hasPushFlag },
      },
      "/api/users/me": { id: 1, username: "rin", display_name: "Rin", needs_onboarding: false },
      "/api/notifications/": { items: state.items, next_cursor: null },
      "/api/notifications/push": {
        is_available: state.hasPushKeys,
        public_key: state.hasPushKeys ? "key" : "",
      },
      "/api/notifications/unread-count": { count: state.items.length },
    };
    if (!(pathname in answers)) throw new Error(`Unexpected request: ${pathname}`);
    return Response.json(answers[pathname]);
  });
  return state;
});

const follow: AppNotification = {
  id: 1,
  kind: "follow",
  actor: { username: "kai", display_name: "Kai", avatar_url: "" },
  clan: null,
  post: null,
  role: null,
  invite_code: null,
  is_new_leader: false,
  has_bye: false,
  war_outcome: null,
  about: null,
  is_upheld: null,
  reason: null,
  is_read: false,
  created_at: "2027-01-01T00:00:00Z",
};

/** The header: a bell that is always there, and a list that exists while it is open. */
function Header({ isOpen }: { isOpen: boolean }) {
  const { count } = useUnreadCount();
  return (
    <>
      <output aria-label="Bell">{count}</output>
      {isOpen && <NotificationsContainer />}
    </>
  );
}

const page = (isOpen: boolean) => (
  <QueryProvider>
    <Header isOpen={isOpen} />
  </QueryProvider>
);
const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => {
  vi.useFakeTimers();
  Object.assign(server, { items: [], hasPushFlag: true, hasPushKeys: false });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

afterAll(() => {
  vi.unstubAllGlobals();
});

it("shows what is new when the bell is opened again", async () => {
  const { rerender } = render(page(true));
  await wait(100);
  expect(screen.getByText(/^Nothing yet/)).toBeTruthy();

  rerender(page(false));
  server.items = [follow];
  rerender(page(true));
  await wait(100); // well before the count is asked for again

  expect(screen.getByText("Kai")).toBeTruthy();
});

it("updates an open list when the unread count changes", async () => {
  render(page(true));
  await wait(100);
  expect(screen.getByText(/^Nothing yet/)).toBeTruthy();

  server.items = [follow];
  await wait(61_000);

  expect(screen.getByLabelText("Bell").textContent).toBe("1");
  expect(screen.getByText("Kai")).toBeTruthy();
});

it.each([
  { hasPushFlag: true, hasPushKeys: true, isShown: true },
  { hasPushFlag: false, hasPushKeys: true, isShown: false },
  { hasPushFlag: true, hasPushKeys: false, isShown: false },
])("offers push only with the flag and the keys: %o", async ({ isShown, ...push }) => {
  Object.assign(server, push);
  render(page(true));
  await wait(100);
  expect(screen.queryByText("Notifications on this device") !== null).toBe(isShown);
});
