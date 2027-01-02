// @vitest-environment happy-dom
import type { ReactElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clanKeys } from "../hooks/clan-keys";
import type { ClanDetails } from "../model/clan";
import { ClanMembershipContainer } from "./ClanMembershipContainer";
import { CreateClanButtonContainer } from "./CreateClanButtonContainer";

/** What each endpoint answers; a test swaps one to break or mend it. */
const answers = vi.hoisted(() => {
  const byPath: Record<string, () => Response | Promise<Response>> = {};
  // Hoisted, because the API client takes `fetch` when its module loads.
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const { pathname } = new URL(input instanceof Request ? input.url : String(input));
    if (!byPath[pathname]) throw new Error(`Unexpected request: ${pathname}`);
    return byPath[pathname]();
  });
  return byPath;
});

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  usePathname: () => "/clans",
}));

const clan: ClanDetails = {
  slug: "shadow-garden",
  name: "Shadow Garden",
  tag: "SHDW",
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
  viewer: { role: null, has_pending_application: false, permissions: [] },
};

const user = { username: "rin", display_name: "Rin", needs_onboarding: false };
const noClan = { clan: null, pending_applications: [] };
const serverError = () => Response.json({ code: "server_error", message: "Down" }, { status: 500 });

let queryClient: QueryClient;

beforeEach(() => {
  answers["/api/users/me"] = () => Response.json(user);
  answers["/api/clans/me"] = () => Response.json(noClan);
  answers["/api/flags/"] = () => Response.json({ flags: { clans: true, "clans.create": true } });
  queryClient = new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } });
});

afterEach(() => {
  cleanup();
  queryClient.clear();
});

afterAll(() => {
  vi.unstubAllGlobals();
});

const show = (ui: ReactElement) =>
  render(<QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>);

const skeleton = () => document.querySelector("[data-slot=skeleton]");

describe.each([
  { name: "ClanMembershipContainer", ui: <ClanMembershipContainer clan={clan} />, button: /^join/i },
  { name: "CreateClanButtonContainer", ui: <CreateClanButtonContainer />, button: /create clan/i },
])("$name while it is unknown whether the visitor has a clan", ({ ui, button }) => {
  it("shows a skeleton, and no button, while loading", async () => {
    let answer: (response: Response) => void = () => {};
    answers["/api/clans/me"] = () => new Promise<Response>((resolve) => (answer = resolve));
    show(ui);

    await vi.waitFor(() => expect(queryClient.isFetching({ queryKey: ["clans"] })).toBe(1));
    expect(skeleton()).not.toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();

    await act(async () => answer(Response.json(noClan)));
    expect(await screen.findByRole("button", { name: button })).toBeTruthy();
    expect(skeleton()).toBeNull();
  });

  it.each(["/api/clans/me", "/api/users/me"])("offers a retry when %s fails, and recovers", async (path) => {
    const works = answers[path];
    answers[path] = serverError;
    show(ui);

    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(skeleton()).toBeNull();
    expect(screen.queryByRole("button", { name: button })).toBeNull();

    answers[path] = works;
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByRole("button", { name: button })).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("keeps the button when only a later refresh fails", async () => {
    show(ui);
    await screen.findByRole("button", { name: button });

    answers["/api/clans/me"] = serverError;
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: clanKeys.all });
      // React Query tells its components on the next tick.
      await new Promise((resolve) => setTimeout(resolve));
    });

    expect(queryClient.getQueryState(clanKeys.mine(user.username))?.status).toBe("error");
    expect(screen.getByRole("button", { name: button })).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("ClanMembershipContainer", () => {
  it("asks to sign in when the retry finds the session has ended", async () => {
    const signedOut = () =>
      Response.json({ code: "not_authenticated", message: "Sign in" }, { status: 401 });
    answers["/api/clans/me"] = signedOut;
    show(<ClanMembershipContainer clan={clan} />);
    await screen.findByRole("alert");

    answers["/api/users/me"] = signedOut;
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByRole("button", { name: /sign in/i })).toBeTruthy();
  });

  it("keeps a member's own button, since their role comes with the clan", async () => {
    answers["/api/clans/me"] = serverError;
    const viewer: ClanDetails["viewer"] = { ...clan.viewer, role: "member" };
    show(<ClanMembershipContainer clan={{ ...clan, viewer }} />);

    await vi.waitFor(() =>
      expect(queryClient.getQueryState(clanKeys.mine(user.username))?.status).toBe("error"),
    );
    expect(await screen.findByRole("button", { name: /member/i })).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
