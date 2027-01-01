// @vitest-environment happy-dom
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, expect, it, vi } from "vitest";
import { Toaster } from "@/components/ui/toast";
import { QueryProvider } from "@/providers/query-provider";
import { SettingsContainer } from "./SettingsContainer";

const server = vi.hoisted(() => {
  const state = {
    user: null as object | null,
    flags: {} as Record<string, boolean>,
    hasPushKeys: true,
    isFailing: false,
    groups: {} as Record<string, string>,
  };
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
      return Response.json({ is_available: state.hasPushKeys, public_key: "key" });
    }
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
  document.cookie = "csrftoken=token";
  Object.assign(server, {
    user: { id: 1, username: "rin" },
    flags: {},
    hasPushKeys: true,
    isFailing: false,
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

it("says so when notifications are switched off", async () => {
  server.flags = { notifications: false };
  open();
  expect(await screen.findByText("Notifications are switched off right now.")).toBeTruthy();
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
