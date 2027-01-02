// @vitest-environment happy-dom
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, expect, it, vi } from "vitest";
import { Toaster } from "@/components/ui/toast";
import { QueryProvider } from "@/providers/query-provider";
import { SettingsContainer } from "./SettingsContainer";

const router = vi.hoisted(() => ({ replace: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  useSearchParams: () => new URLSearchParams(window.location.search),
}));

const server = vi.hoisted(() => {
  const state = {
    user: null as object | null,
    flags: {} as Record<string, boolean>,
    hasPushKeys: true,
    /** The answer about popups never comes. */
    isPushStuck: false,
    isLogoutFailing: false,
    isFailing: false,
    groups: {} as Record<string, string>,
    blocked: [] as string[],
    isPrivate: false,
    saved: [] as string[],
    requests: [] as string[],
    followers: [] as string[],
    dataExport: null as object | null,
    /** The clan that the person leads. */
    leads: null as string | null,
  };
  const people = (names: string[]) => ({
    items: names.map((username) => ({ username, display_name: "", avatar_url: "" })),
    next_cursor: null,
  });
  const savedPost = (id: string) => ({
    public_id: id,
    author: { username: "aki", display_name: "Aki", avatar_url: "" },
    title: `Post ${id}`,
    caption: "",
    category: { id: 1, name: "Art", slug: "art" },
    poll_options: [],
    image_url: "",
    likes_count: 0,
    comments_count: 0,
    is_bookmarked: true,
    created_at: "2027-01-01T00:00:00Z",
  });
  const settings = () => ({
    groups: Object.entries(state.groups).map(([group, choice]) => ({
      group,
      choice,
      choices: group === "clan_changes" ? ["popup", "bell"] : ["popup", "bell", "off"],
    })),
    pause: { is_paused: false, until: null },
    quiet_hours: { is_on: false, start: "23:00", end: "07:00", time_zone: "UTC" },
    hide_details: false,
  });
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const request = input instanceof Request ? input : new Request(input);
    const { pathname } = new URL(request.url);
    if (pathname === "/api/flags/") return Response.json({ flags: state.flags });
    if (pathname === "/api/users/me") {
      return Response.json(state.user ?? {}, { status: state.user ? 200 : 401 });
    }
    if (pathname === "/api/notifications/push") {
      if (state.isPushStuck) return new Promise<Response>(() => undefined);
      return Response.json({ is_available: state.hasPushKeys, public_key: "key" });
    }
    if (pathname === "/api/users/logout") {
      if (state.isLogoutFailing) return Response.json({ code: "x", message: "x" }, { status: 500 });
      state.user = null;
      return new Response(null, { status: 204 });
    }
    if (pathname === "/api/exports/latest") return Response.json(state.dataExport);
    if (pathname === "/api/exports/") {
      if (state.isFailing) {
        const message = "Downloads aren't available right now.";
        return Response.json({ code: "export_unavailable", message }, { status: 503 });
      }
      state.dataExport = { status: "pending", created_at: "2027-01-02T10:00:00Z", file: null };
      return Response.json(state.dataExport, { status: 201 });
    }
    if (pathname === "/api/exports/e1/link") {
      return Response.json({ url: "#the-file" });
    }
    if (pathname === "/api/users/me/deletion") {
      if (state.leads) {
        const message = `You lead ${state.leads}. Hand it to another member or disband it first.`;
        return Response.json({ code: "leads_a_clan", message }, { status: 409 });
      }
      if ((await request.json()).confirm_username === "rin") state.user = null;
      return new Response(null, { status: 204 });
    }
    const unblocked = pathname.match(/^\/api\/users\/(\w+)\/block$/)?.[1];
    if (unblocked && !state.isFailing) {
      state.blocked = state.blocked.filter((name) => name !== unblocked);
      return new Response(null, { status: 204 });
    }
    if (pathname === "/api/users/me/blocks" && !state.isFailing) {
      return Response.json(
        state.blocked.map((username) => ({ username, display_name: "", avatar_url: "" })),
      );
    }
    if (pathname.endsWith("/profile") && !state.isFailing) {
      if (request.method === "PATCH") {
        state.isPrivate = (await request.json()).is_private;
        if (!state.isPrivate) state.followers.push(...state.requests.splice(0));
      }
      return Response.json({ username: "rin", is_private: state.isPrivate });
    }
    const accepted = pathname.match(/follow-requests\/(\w+)\/accept$/)?.[1];
    if (accepted) {
      state.requests = state.requests.filter((name) => name !== accepted);
      state.followers.push(accepted);
      return new Response(null, { status: 204 });
    }
    const removed = pathname.match(/me\/followers\/(\w+)$/)?.[1];
    if (removed) {
      state.followers = state.followers.filter((name) => name !== removed);
      return new Response(null, { status: 204 });
    }
    if (pathname === "/api/users/me/follow-requests") return Response.json(people(state.requests));
    if (pathname === "/api/posts/saved" && !state.isFailing) {
      return Response.json({ items: state.saved.map(savedPost), next_cursor: null });
    }
    const unsaved = pathname.match(/^\/api\/posts\/(\w+)\/bookmark$/)?.[1];
    if (unsaved) {
      state.saved = state.saved.filter((id) => id !== unsaved);
      return Response.json({ bookmarked: false });
    }
    if (pathname === "/api/users/me/followers") return Response.json(people(state.followers));
    if (state.isFailing) return Response.json({ code: "x", message: "x" }, { status: 500 });
    if (request.method === "PATCH") Object.assign(state.groups, (await request.json()).groups);
    return Response.json(settings());
  });
  return state;
});

const open = () =>
  render(
    <QueryProvider>
      <Toaster />
      <SettingsContainer />
    </QueryProvider>,
  );
const choice = (name: string) => screen.findByRole("combobox", { name });
const shown = async (name: string) =>
  (await choice(name)).querySelector("[data-slot=select-value]")?.textContent;

async function pick(name: string, option: string) {
  fireEvent.click(await choice(name));
  const item = await screen.findByRole("option", { name: option });
  fireEvent.pointerDown(item);
  fireEvent.click(item);
  await waitFor(() => expect(screen.queryByRole("listbox")).toBeNull());
}

beforeEach(() => {
  router.replace.mockClear();
  document.cookie = "csrftoken=token";
  Object.assign(server, {
    user: { id: 1, username: "rin", email: "rin@example.com" },
    flags: {},
    hasPushKeys: true,
    isPushStuck: false,
    isLogoutFailing: false,
    isFailing: false,
    blocked: ["kuro"],
    leads: null,
    dataExport: null,
    groups: {
      comments: "popup",
      followers: "bell",
      clan_requests: "popup",
      clan_changes: "popup",
      clan_wars: "popup",
    },
  });
});
afterEach(cleanup);
afterAll(() => {
  vi.unstubAllGlobals();
});

it("shows a labelled choice for each group", async () => {
  open();
  expect(await shown("Followers")).toBe("Bell only");
  for (const name of [
    "Comments and replies",
    "Invites and applications",
    "Important clan changes",
    "Clan wars",
  ]) {
    expect(await shown(name)).toBe("Bell and popup");
  }
});

it("offers only what the API allows", async () => {
  open();
  fireEvent.click(await choice("Important clan changes"));
  const list = await screen.findByRole("listbox");
  const options = within(list).getAllByRole("option");
  expect(options.map((option) => option.textContent)).toEqual(["Bell and popup", "Bell only"]);
});

it("saves a choice and still has it after a reload", async () => {
  const { unmount } = open();
  await pick("Comments and replies", "Off");
  await waitFor(() => expect(server.groups.comments).toBe("off"));
  unmount();
  open();
  expect(await shown("Comments and replies")).toBe("Off");
});

it("puts the old choice back with a message when saving fails", async () => {
  open();
  await choice("Comments and replies");
  server.isFailing = true;
  await pick("Comments and replies", "Off");
  expect((await screen.findAllByText("We couldn't save that. Try again.")).length).toBeTruthy();
  expect(await shown("Comments and replies")).toBe("Bell and popup");
});

it("keeps two quick changes", async () => {
  open();
  await pick("Comments and replies", "Off");
  await pick("Clan wars", "Bell only");
  await waitFor(() => expect(server.groups).toMatchObject({ comments: "off", clan_wars: "bell" }));
  expect(await shown("Comments and replies")).toBe("Off");
  expect(await shown("Clan wars")).toBe("Bell only");
});

it("offers to try again when loading fails", async () => {
  server.isFailing = true;
  open();
  const retry = await screen.findByText("Try again", undefined, { timeout: 4000 });
  server.isFailing = false;
  fireEvent.click(retry);
  expect(await choice("Followers")).toBeTruthy();
});

it("asks a signed-out visitor to log in", async () => {
  server.user = null;
  open();
  expect((await screen.findByText("Log in")).getAttribute("href")).toBe("/login?next=%2Fsettings");
});

const menuGroups = () =>
  within(screen.getByRole("navigation", { name: "Settings" }))
    .getAllByRole("heading", { level: 2 })
    .map((heading) => heading.textContent);

it("lists the groups in order, with what you get open first", async () => {
  open();
  await screen.findByRole("button", { name: /^Popups/ });
  expect(menuGroups()).toEqual([
    "Account",
    "Privacy and safety",
    "Notifications",
    "Popups",
    "Content",
    "Support and about",
    "Log out",
    "Danger zone",
  ]);
  const first = screen.getByRole("button", { name: /^What you get/ });
  expect(first.getAttribute("aria-current")).toBe("true");
});

it("keeps account, support and log out while notifications are switched off", async () => {
  server.flags = { notifications: false };
  open();
  await waitFor(() => expect(menuGroups()).toEqual([
      "Account",
      "Privacy and safety",
      "Content",
      "Support and about",
      "Log out",
      "Danger zone",
    ]));
  const first = screen.getByRole("button", { name: /^Account details/ });
  expect(first.getAttribute("aria-current")).toBe("true");
});

it("doesn't wait for the answer about popups", async () => {
  server.isPushStuck = true;
  open();
  expect(await choice("Followers")).toBeTruthy();
  expect(menuGroups()).toEqual([
    "Account",
    "Privacy and safety",
    "Notifications",
    "Content",
    "Support and about",
    "Log out",
    "Danger zone",
  ]);
});

it("shows the email and the username", async () => {
  open();
  fireEvent.click(await screen.findByRole("button", { name: /^Account details/ }));
  expect(screen.getByText("rin@example.com")).toBeTruthy();
  expect(screen.getByText("@rin")).toBeTruthy();
});

it.each([
  [/^Edit profile/, "/profile?edit=1"],
  [/^Help and contact/, "/support"],
  [/^Report a problem/, "mailto:support@senkaihub.com?subject=Problem%20report"],
  [/^Community guidelines/, "/guidelines"],
  [/^Terms/, "/terms"],
  [/^Privacy Policy/, "/privacy"],
])("links %s to %s", async (name, href) => {
  open();
  expect((await screen.findByRole("link", { name })).getAttribute("href")).toBe(href);
});

it("logs out and goes to the login page", async () => {
  open();
  fireEvent.click(await screen.findByRole("button", { name: /^Log out/ }));
  await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
  expect(screen.queryByText("Log in to see your settings.")).toBeNull();
});

it("stays with a message when logging out fails", async () => {
  server.isLogoutFailing = true;
  open();
  fireEvent.click(await screen.findByRole("button", { name: /^Log out/ }));
  expect((await screen.findAllByText("We couldn't log you out. Try again.")).length).toBeTruthy();
  expect(router.replace).not.toHaveBeenCalled();
  expect(await choice("Followers")).toBeTruthy();
});

it.each([
  [{ hasPushKeys: true }, true],
  [{ hasPushKeys: false }, false],
  [{ flags: { "notifications.push": false } }, false],
])("shows the popup sections only while the server sends popups: %o", async (push, isShown) => {
  Object.assign(server, push);
  open();
  await choice("Followers");
  expect(screen.queryByRole("button", { name: /^Popups/ }) !== null).toBe(isShown);
});

it("opens a section and comes back with the keyboard focus on its row", async () => {
  open();
  const row = await screen.findByRole("button", { name: /^Popups/ });
  fireEvent.click(row);
  expect(row.getAttribute("aria-current")).toBe("true");
  fireEvent.click(screen.getByRole("button", { name: "Back to Settings" }));
  expect(document.activeElement).toBe(row);
});

it("lists blocked accounts and unblocks one", async () => {
  open();
  fireEvent.click(await screen.findByRole("button", { name: /^Blocked accounts/ }));
  fireEvent.click(await screen.findByRole("button", { name: "Unblock kuro" }));
  expect(await screen.findByText("You haven't blocked anybody")).toBeTruthy();
});

it("opens private account from a link, accepts a request and removes a follower", async () => {
  window.history.replaceState(null, "", "/settings?section=private");
  Object.assign(server, { isPrivate: true, requests: ["kuro", "shiro"], followers: [] });
  open();
  fireEvent.click(await screen.findByRole("button", { name: "Accept kuro" }));
  fireEvent.click(await screen.findByRole("button", { name: "Remove kuro" }));
  expect(await screen.findByText("Nobody follows you yet.")).toBeTruthy();
  // Going public lets in who still waits.
  fireEvent.click(screen.getByRole("switch", { name: "Private account" }));
  expect(await screen.findByRole("button", { name: "Remove shiro" })).toBeTruthy();
  expect(screen.queryByText("Follow requests")).toBeNull();
  window.history.replaceState(null, "", "/settings");
});

it("lists saved posts and takes one out", async () => {
  server.saved = ["p1", "p2"];
  open();
  fireEvent.click(await screen.findByRole("button", { name: /^Saved posts/ }));
  expect(await screen.findAllByText(/^Post p/)).toHaveLength(2);
  fireEvent.click(screen.getAllByRole("button", { name: "Remove bookmark" })[0]);
  await waitFor(() => expect(screen.queryByText("Post p1")).toBeNull());
  fireEvent.click(screen.getByRole("button", { name: "Remove bookmark" }));
  expect(await screen.findByText("No saved posts")).toBeTruthy();
});

it("says so when the saved posts don't load", async () => {
  server.isFailing = true;
  open();
  fireEvent.click(await screen.findByRole("button", { name: /^Saved posts/ }));
  const retry = await screen.findByRole("button", { name: "Try again" }, { timeout: 15_000 });
  Object.assign(server, { isFailing: false, saved: ["p1"] });
  fireEvent.click(retry);
  expect(await screen.findByText("Post p1")).toBeTruthy();
}, 20_000);

async function askToDelete(typed: string) {
  fireEvent.click(await screen.findByRole("button", { name: /^Delete account/ }));
  const dialog = await screen.findByRole("alertdialog");
  fireEvent.change(within(dialog).getByRole("textbox"), { target: { value: typed } });
  return within(dialog).getByRole("button", { name: "Delete account" });
}

it("deletes the account only after the username was typed, then goes to the login page", async () => {
  open();
  const confirm = await askToDelete("ri");
  expect(confirm.hasAttribute("disabled")).toBe(true);
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "rin" } });
  fireEvent.click(confirm);
  await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
  expect(server.user).toBeNull();
  expect(screen.queryByText("Log in to see your settings.")).toBeNull();
});

it("offers the download but no deletion while that is switched off", async () => {
  server.flags = { "account.deletion": false };
  open();
  await screen.findByRole("button", { name: /^Download my data/ });
  await waitFor(() =>
    expect(screen.queryByRole("button", { name: /^Delete account/ })).toBeNull(),
  );
});

it("tells a clan leader what to do first", async () => {
  server.leads = "Alpha";
  open();
  fireEvent.click(await askToDelete("rin"));
  expect((await screen.findAllByText(/^You lead Alpha/)).length).toBeTruthy();
  expect(router.replace).not.toHaveBeenCalled();
});

it("asks for a copy of the data, and downloads it once it is ready", async () => {
  window.history.replaceState(null, "", "/settings?section=data");
  const { unmount } = open();
  server.isFailing = true;
  fireEvent.click(await screen.findByRole("button", { name: "Ask for my data" }));
  expect((await screen.findAllByText("Downloads aren't available right now.")).length).toBeTruthy();
  server.isFailing = false;
  fireEvent.click(screen.getByRole("button", { name: "Ask for my data" }));
  expect(await screen.findByText(/^We're preparing your file/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Ask for my data" })).toBeNull();

  unmount();
  server.dataExport = { ...server.dataExport, status: "ready",
    file: { id: "e1", size: 2048, expires_at: "2027-01-09T10:00:00Z" },
  };
  open();
  fireEvent.click(await screen.findByRole("button", { name: "Download" }));
  await waitFor(() => expect(window.location.hash).toBe("#the-file"));
  window.history.replaceState(null, "", "/settings");
});
