// @vitest-environment happy-dom
import type { ReactElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, expect, it, vi } from "vitest";
import { allNotificationsKey } from "@/features/notifications";
import { Toaster } from "@/components/ui/toast";
import type { ClanDetails } from "../model/clan";
import { ClanVaultsContainer } from "./ClanVaultsContainer";
import { VaultPageContainer } from "./VaultPageContainer";

/** A small stand-in for the API: what it answers depends on the progress saved in it. */
const api = vi.hoisted(() => {
  const state = {
    unit: 5,
    vaults: [7],
    isPostsDown: false,
    requests: [] as string[],
    clan: {},
    uploadType: "",
    imports: [] as { entries: unknown[]; dry_run: boolean }[],
  };
  const posts = [
    { id: "p3", title: "About three", unlock: 3 },
    { id: "p8", title: "Marker eight", unlock: 8 },
    { id: "p9", title: "Marker nine", unlock: 9 },
  ];
  const series = (id: number) => ({
    id,
    title: id === 1 ? "Frieren" : "Dandadan",
    title_native: "",
    kind: "anime",
    total_units: 28,
    total_confirmed: true,
  });
  const vault = (id: number) => ({
    id,
    series: series(id === 7 ? 1 : 2),
    my_unit: state.unit,
    unlocked_count: posts.filter((post) => post.unlock <= state.unit).length,
    locked_count: posts.filter((post) => post.unlock > state.unit).length,
  });
  const post = ({ id, title, unlock }: (typeof posts)[number]) => ({
    public_id: id,
    author: { username: "mika", display_name: "Mika", avatar_url: "" },
    title,
    caption: "text",
    category: { id: 1, name: "Discussion", slug: "discussion" },
    clan: null,
    audience: "clan",
    unlock_unit: unlock,
    image_url: "",
    is_spoiler: false,
    poll_options: [],
    likes_count: 0,
    comments_count: 0,
    created_at: "2026-12-01T00:00:00Z",
  });
  const answer = async (method: string, path: string, request: Request): Promise<Response> => {
    if (path === "/api/users/me") {
      return Response.json({ username: "rin", display_name: "Rin", needs_onboarding: false });
    }
    if (path === "/api/flags/") return Response.json({ flags: {} });
    if (path === "/api/tracker/series") return Response.json({ items: [series(2)], next_cursor: null });
    if (method === "PUT" && path === "/api/tracker/me/progress/1") {
      state.unit = (await request.json()).unit;
      return Response.json({ series: series(1), unit: state.unit, source: "self", updated_at: "" });
    }
    if (path === "/api/tracker/me/import/read") {
      state.uploadType = request.headers.get("content-type") ?? "";
      const match = { series: series(1), unit: 9, current_unit: state.unit };
      return Response.json({
        column_names: ["Title", "Progress"],
        columns: { title: 0, unit: 1, kind: null },
        matches: [match, { series: series(2), unit: 4, current_unit: 0 }],
        already_count: 1,
        unmatched_count: 1,
        unmatched: [{ title: "Nothing we know", reason: "not_found" }],
      });
    }
    if (path === "/api/tracker/me/import") {
      const body = await request.json();
      state.imports.push(body);
      if (!body.dry_run) state.unit = 9;
      return Response.json({ updated: body.entries.length, unchanged: 0, unlocks: 2 });
    }
    if (path === "/api/clans/alpha/vaults" && method === "POST") {
      state.vaults.push(8);
      return Response.json(vault(8), { status: 201 });
    }
    if (path === "/api/clans/alpha/vaults") return Response.json(state.vaults.map(vault));
    if (path === "/api/clans/alpha/vaults/7" && method === "DELETE") {
      state.vaults = [];
      return new Response(null, { status: 204 });
    }
    if (path === "/api/clans/alpha/vaults/7/posts") {
      if (state.isPostsDown) return Response.json({ code: "down", message: "Down" }, { status: 400 });
      return Response.json({
        items: posts.filter((item) => item.unlock <= state.unit).map(post),
        next_cursor: null,
        locked: posts
          .filter((item) => item.unlock > state.unit)
          .map((item) => ({ unlock_unit: item.unlock, count: 1 })),
      });
    }
    if (path === "/api/clans/alpha") return Response.json(state.clan);
    return Response.json({}); // view pings and the like
  };
  // Hoisted, because the API client takes `fetch` when its module loads.
  vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(input, init);
    const { pathname } = new URL(request.url);
    state.requests.push(`${request.method} ${pathname}`);
    return answer(request.method, pathname, request);
  });
  return state;
});

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/clan/alpha/vaults/7",
}));

const clan: ClanDetails = {
  slug: "alpha",
  name: "Alpha",
  tag: "ALP",
  motto: "",
  description: "",
  focus: { slug: "general", name: "General" },
  join_policy: "open",
  member_count: 3,
  max_members: 50,
  season_vp: null,
  season_rank: null,
  awards: [],
  crest_url: "",
  banner_url: "",
  role_titles: {},
  is_suspended: false,
  leader: null,
  created_at: "2026-12-01T00:00:00Z",
  viewer: { role: "leader", has_pending_application: false, permissions: ["manage_vaults"] },
};

let queryClient: QueryClient;

beforeEach(() => {
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      disconnect() {}
      unobserve() {}
    },
  );
  document.cookie = "csrftoken=token";
  Object.assign(api, { unit: 5, vaults: [7], isPostsDown: false, requests: [], clan, imports: [] });
  router.push.mockClear();
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
});

afterEach(() => {
  cleanup();
  queryClient.clear();
});

afterAll(() => {
  vi.unstubAllGlobals();
});

const show = (ui: ReactElement) =>
  render(
    <QueryClientProvider client={queryClient}>
      {ui}
      <Toaster />
    </QueryClientProvider>,
  );

const showVault = async () => {
  show(<VaultPageContainer slug="alpha" vaultId={7} initialClan={clan} />);
  await screen.findByText("About three");
};

const saveProgress = (unit: number) => {
  fireEvent.change(screen.getByLabelText(/watched up to episode/i), {
    target: { value: String(unit) },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save" }));
};

/** Everything React Query holds, as text. */
const cached = () =>
  JSON.stringify(
    queryClient
      .getQueryCache()
      .getAll()
      .map((query) => query.state.data),
  );

it("shows locked posts as counts only", async () => {
  await showVault();
  expect(screen.getByText("Episode 8: 1 post")).toBeTruthy();
  expect(screen.getByText("Episode 9: 1 post")).toBeTruthy();
  expect(cached()).not.toContain("Marker");
});

it("asks before unlocking, then shows the new posts and counts and says so", async () => {
  await showVault();
  saveProgress(8);

  const dialog = await screen.findByRole("alertdialog");
  expect(dialog.textContent).toContain("This unlocks posts up to episode 8.");
  expect(api.requests).not.toContain("PUT /api/tracker/me/progress/1");
  fireEvent.click(within(dialog).getByRole("button", { name: "Unlock" }));

  const post = await screen.findByText("Marker eight");
  expect(post.closest(".motion-safe\\:animate-in")).toBeTruthy();
  expect(screen.getByText("About three").closest(".motion-safe\\:animate-in")).toBeNull();
  await waitFor(() => expect(screen.queryByText("Episode 8: 1 post")).toBeNull());
  const message = await screen.findByText("1 post unlocked, up to episode 8.");
  expect(message.closest("[aria-live=polite]")).toBeTruthy();
});

it("saves without asking when nothing opens", async () => {
  await showVault();
  saveProgress(6);
  await waitFor(() => expect(api.unit).toBe(6));
  expect(screen.queryByRole("alertdialog")).toBeNull();
});

it("refuses a number the series doesn't have", async () => {
  await showVault();
  saveProgress(29);
  expect((await screen.findByRole("alert")).textContent).toContain("from 0 to 28");
  expect(api.unit).toBe(5);
});

it("takes posts out of memory when progress goes down, even if the list can't be loaded", async () => {
  api.unit = 9;
  await showVault();
  await screen.findByText("Marker nine");
  queryClient.setQueryData([...allNotificationsKey, "rin", "list", "all"], "Marker notification");
  expect(cached()).toContain("Marker nine");

  api.isPostsDown = true;
  saveProgress(4);
  await screen.findByText("We couldn't load the posts");
  expect(screen.queryByText("Marker nine")).toBeNull();
  expect(cached()).not.toContain("Marker");
  expect(router.refresh).toHaveBeenCalled();
});

it("archives the vault and goes back to the others", async () => {
  await showVault();
  fireEvent.click(screen.getByRole("button", { name: "Archive" }));
  fireEvent.click(await screen.findByRole("button", { name: "Archive vault" }));
  await waitFor(() => expect(router.push).toHaveBeenCalledWith("/clan/alpha?tab=vaults"));
  expect(api.vaults).toEqual([]);
});

it("says so when the vault isn't there", async () => {
  show(<VaultPageContainer slug="alpha" vaultId={99} initialClan={clan} />);
  expect(await screen.findByText("You can't open this vault")).toBeTruthy();
});

it("lists a new vault right after it was opened", async () => {
  show(<ClanVaultsContainer clan={clan} />);
  await screen.findByRole("link", { name: "Open the Frieren vault" });
  fireEvent.click(screen.getByRole("button", { name: "Open a vault" }));
  fireEvent.change(await screen.findByRole("combobox"), { target: { value: "danda" } });
  fireEvent.click(await screen.findByRole("option", { name: /Dandadan/ }));
  fireEvent.click(screen.getByRole("button", { name: "Open vault" }));
  expect(await screen.findByRole("link", { name: "Open the Dandadan vault", hidden: true })).toBeTruthy();
});

it("doesn't offer members without the permission to open or archive one", async () => {
  const member = { ...clan, viewer: { ...clan.viewer, role: "member" as const, permissions: [] } };
  show(<VaultPageContainer slug="alpha" vaultId={7} initialClan={member} />);
  await screen.findByText("About three");
  expect(screen.queryByRole("button", { name: "Archive" })).toBeNull();
  cleanup();
  show(<ClanVaultsContainer clan={member} />);
  await screen.findByRole("link", { name: "Open the Frieren vault" });
  expect(screen.queryByRole("button", { name: "Open a vault" })).toBeNull();
});

it("imports only what was ticked, after a dry run, and shows what opened", async () => {
  await showVault();
  fireEvent.click(screen.getByRole("button", { name: "Import a list" }));
  const file = new File(["Title,Progress"], "list.csv", { type: "text/csv" });
  fireEvent.change(await screen.findByLabelText("Your list"), { target: { files: [file] } });
  // Not a click: happy-dom takes a required file field for empty here.
  fireEvent.submit(screen.getByRole<HTMLButtonElement>("button", { name: "Read the list" }).form!);

  const match = await screen.findByRole("checkbox", { name: /Frieren/ });
  expect(api.uploadType).toMatch(/^multipart\/form-data; boundary=/);
  expect(screen.getByText(/Nothing we know: not in our catalogue/)).toBeTruthy();
  const next = screen.getByRole<HTMLButtonElement>("button", { name: "See what changes" });
  fireEvent.click(next);
  expect(api.imports).toEqual([]);

  fireEvent.click(match);
  fireEvent.click(next);
  expect(await screen.findByText("1 series will be updated. This unlocks 2 posts.")).toBeTruthy();
  expect(api.unit).toBe(5);

  fireEvent.click(screen.getByRole("button", { name: "Confirm import" }));
  expect(await screen.findByText("Marker nine")).toBeTruthy();
  const entries = [{ series_id: 1, unit: 9 }];
  expect(api.imports).toEqual([
    { entries, dry_run: true },
    { entries, dry_run: false },
  ]);
  await waitFor(() => expect(screen.queryByRole("dialog", { name: "Import a list" })).toBeNull());
});
