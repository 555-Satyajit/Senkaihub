// @vitest-environment happy-dom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { QueryProvider } from "@/providers/query-provider";
import { ProfileContainer } from "./ProfileContainer";

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const server = vi.hoisted(() => {
  const state = { isRequested: false };
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const request = input instanceof Request ? input : new Request(input);
    const { pathname } = new URL(request.url);
    if (pathname === "/api/users/me") return Response.json({ username: "me", is_onboarded: true });
    if (pathname.endsWith("/follow")) {
      state.isRequested = request.method === "POST";
      return new Response(null, { status: 204 });
    }
    if (pathname === "/api/users/aki/card") {
      return Response.json({
        username: "aki",
        display_name: "Aki",
        avatar_url: "",
        is_private: true,
        is_requested: state.isRequested,
      });
    }
    if (pathname === "/api/users/aki/profile") {
      return Response.json({ code: "private_profile", message: "x" }, { status: 403 });
    }
    return Response.json({ items: [], next_cursor: null });
  });
  return state;
});

beforeEach(() => {
  document.cookie = "csrftoken=token";
  server.isRequested = false;
});
afterEach(cleanup);

it("shows a private account without numbers, and asks and withdraws", async () => {
  render(
    <QueryProvider>
      <ProfileContainer username="aki" />
    </QueryProvider>,
  );
  expect(await screen.findByRole("heading", { name: "Aki" })).toBeTruthy();
  expect(screen.getByText("This account is private. Follow to see their posts.")).toBeTruthy();
  expect(screen.queryByText("Followers")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Follow" }));
  fireEvent.click(await screen.findByRole("button", { name: "Requested" }));
  expect(await screen.findByRole("button", { name: "Follow" })).toBeTruthy();
});
