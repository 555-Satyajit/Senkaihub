// @vitest-environment happy-dom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, expect, it, vi } from "vitest";
import { CreatePostContainer } from "./CreatePostContainer";

const api = vi.hoisted(() => {
  const state = { vaultStatus: 200, sent: [] as Record<string, unknown>[] };
  const vault = {
    id: 7,
    series: {
      id: 1,
      title: "Frieren",
      title_native: "",
      kind: "anime",
      total_units: 28,
      total_confirmed: true,
    },
    my_unit: 5,
    unlocked_count: 0,
    locked_count: 0,
  };
  // Hoisted, because the API client takes `fetch` when its module loads.
  vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(input, init);
    const { pathname } = new URL(request.url);
    if (pathname === "/api/users/me") {
      return Response.json({ username: "rin", display_name: "Rin", needs_onboarding: false });
    }
    if (pathname === "/api/clans/me") return Response.json({ clan: null, pending_applications: [] });
    if (pathname === "/api/flags/") return Response.json({ flags: {} });
    if (pathname === "/api/posts/categories") {
      return Response.json([{ id: 1, name: "Fan Art", slug: "fan-art", is_gallery_eligible: true }]);
    }
    if (pathname === "/api/clans/alpha/vaults") {
      return state.vaultStatus === 200
        ? Response.json([vault])
        : Response.json({ code: "x", message: "No" }, { status: state.vaultStatus });
    }
    if (pathname === "/api/posts/") {
      const sent = await request.json();
      state.sent.push(sent);
      return Response.json({ ...sent, public_id: "p1", clan: { slug: sent.clan_slug } });
    }
    throw new Error(`Unexpected request: ${pathname}`);
  });
  return state;
});

const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, back: vi.fn() }) }));

beforeEach(() => {
  document.cookie = "csrftoken=token";
  Object.assign(api, { vaultStatus: 200, sent: [] });
  push.mockClear();
});
afterEach(cleanup);
afterAll(() => {
  vi.unstubAllGlobals();
});

const show = (vault: string) => {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } })}>
      <CreatePostContainer requestedClan="alpha" requestedVault={vault} />
    </QueryClientProvider>,
  );
  fireEvent.change(screen.getByPlaceholderText("Title"), { target: { value: "That ending" } });
  fireEvent.change(screen.getByPlaceholderText(/hype up/), { target: { value: "Wow" } });
};

const post = () => fireEvent.click(screen.getByRole("button", { name: "Post" }));

it("posts in the vault, safe after the author's own progress, and goes back to it", async () => {
  show("7");
  const field = await screen.findByLabelText<HTMLInputElement>("Safe after episode");
  expect(field.value).toBe("5");
  expect(field.required).toBe(true);
  expect(screen.queryByText("Post to")).toBeNull();
  expect(screen.queryByRole("button", { name: "Spoiler" })).toBeNull();
  expect(screen.queryByRole("switch")).toBeNull();

  fireEvent.click(screen.getByRole("button", { name: "One episode more" }));
  fireEvent.click(screen.getByRole("button", { name: "Category" }));
  fireEvent.click(await screen.findByText("Fan Art"));
  post();
  await waitFor(() => expect(push).toHaveBeenCalledWith("/clan/alpha/vaults/7"));
  expect(api.sent).toHaveLength(1);
  expect(api.sent[0]).toMatchObject({
    clan_slug: "alpha",
    audience: "clan",
    vault_id: 7,
    unlock_unit: 6,
    is_spoiler: false,
    include_in_gallery: false,
  });
});

it("doesn't post without an episode", async () => {
  show("7");
  const field = await screen.findByLabelText<HTMLInputElement>("Safe after episode");
  fireEvent.click(screen.getByRole("button", { name: "Category" }));
  fireEvent.click(await screen.findByText("Fan Art"));
  fireEvent.change(field, { target: { value: "" } });
  fireEvent.submit(field.form!);
  expect((await screen.findByRole("alert")).textContent).toContain("from 1 to 28");
  expect(api.sent).toEqual([]);
});

it.each([
  { name: "can't be loaded", vault: "7", status: 500, text: /couldn’t load the vault/ },
  { name: "is another clan's", vault: "7", status: 404, text: /can’t post in this vault/ },
  { name: "is archived", vault: "8", status: 200, text: /can’t post in this vault/ },
  { name: "isn't a number", vault: "seven", status: 200, text: /can’t post in this vault/ },
])("never posts anywhere else when the vault $name", async ({ vault, status, text }) => {
  api.vaultStatus = status;
  show(vault);
  expect(await screen.findByText(text)).toBeTruthy();
  const button = screen.getByRole<HTMLButtonElement>("button", { name: "Post" });
  expect(button.disabled).toBe(true);
  fireEvent.submit(button.form!);
  expect(api.sent).toEqual([]);
});
