// @vitest-environment happy-dom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, expect, it, vi } from "vitest";
import { QueryProvider } from "@/providers/query-provider";
import { OpenNotificationContainer } from "./OpenNotificationContainer";

const router = vi.hoisted(() => ({ replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

const server = vi.hoisted(() => {
  const state = { isSignedIn: true, flags: {}, answer: { status: 200, body: {} as object } };
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const { pathname } = new URL(input instanceof Request ? input.url : String(input));
    if (pathname === "/api/flags/") return Response.json({ flags: state.flags });
    if (pathname === "/api/users/me") {
      return Response.json({ id: 1, username: "rin" }, { status: state.isSignedIn ? 200 : 401 });
    }
    return Response.json(state.answer.body, { status: state.answer.status });
  });
  return state;
});

const open = () => render(<OpenNotificationContainer id={7} />, { wrapper: QueryProvider });

beforeEach(() => {
  router.replace.mockClear();
  server.isSignedIn = true;
  server.flags = {};
});
afterEach(cleanup);
afterAll(() => {
  vi.unstubAllGlobals();
});

it.each([
  [{ kind: "follow", actor: { username: "kai", display_name: "Kai" } }, 200, "/profile/kai"],
  [{ kind: "clan_disbanded", clan: { slug: null, name: "Alpha" } }, 200, "/notifications"],
  [{ code: "not_found", message: "Not found." }, 404, "/notifications"],
])("goes on from %o", async (body, status, href) => {
  server.answer = { status, body };
  open();
  await waitFor(() => expect(router.replace).toHaveBeenCalledWith(href));
});

it("asks a signed-out reader to log in and comes back afterwards", async () => {
  server.isSignedIn = false;
  open();
  const link = await screen.findByText("Log in");
  expect(link.getAttribute("href")).toBe(
    "/login?next=%2Fnotifications%2Fopen%2F7%3Fnotification%3D7",
  );
  expect(router.replace).not.toHaveBeenCalled();
});

it("says so when notifications are switched off, instead of loading forever", async () => {
  server.flags = { notifications: false };
  server.answer = { status: 400, body: { code: "FEATURE_DISABLED", message: "Off." } };
  open();
  expect(await screen.findByText("Notifications are switched off right now.")).toBeTruthy();
  expect(screen.queryByText("Try again")).toBeNull();
  expect(router.replace).not.toHaveBeenCalled();
});
