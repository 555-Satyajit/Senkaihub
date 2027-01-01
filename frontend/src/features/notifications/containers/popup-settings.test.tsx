// @vitest-environment happy-dom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, expect, it, vi } from "vitest";
import { Toaster } from "@/components/ui/toast";
import { QueryProvider } from "@/providers/query-provider";
import { PopupSettingsContainer } from "./PopupSettingsContainer";
import { PopupTimesContainer } from "./PopupTimesContainer";

const server = vi.hoisted(() => {
  const state = {
    isFailing: false,
    /** How far this device's clock is ahead of the server's. */
    clockAheadMs: 0,
    asked: 0,
    saved: [] as object[],
    settings: {} as Record<string, unknown>,
  };
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const request = input instanceof Request ? input : new Request(input);
    const { pathname } = new URL(request.url);
    if (pathname === "/api/flags/") return Response.json({ flags: {} });
    if (pathname === "/api/users/me") return Response.json({ id: 1, username: "rin" });
    if (pathname === "/api/notifications/push") {
      return Response.json({ is_available: true, public_key: "key" });
    }
    if (request.method === "PATCH") {
      if (state.isFailing) return Response.json({ code: "x", message: "x" }, { status: 500 });
      const { pause, ...change } = await request.json();
      state.saved.push(pause ? { pause } : change);
      Object.assign(state.settings, change);
      if (pause) {
        const until = pause === "1h" ? new Date(Date.now() + 3_600_000).toISOString() : null;
        state.settings.pause = { is_paused: pause !== "off", until };
      }
    }
    const { until } = state.settings.pause as { until: string | null };
    // The server's own clock decides when a timed pause is over.
    if (until && Date.now() - state.clockAheadMs >= Date.parse(until)) {
      state.settings.pause = { is_paused: false, until: null };
    }
    if (request.method === "GET") state.asked += 1;
    return Response.json(state.settings);
  });
  return state;
});

const TIME_ZONE = Intl.DateTimeFormat().resolvedOptions().timeZone;
const NIGHT = { is_on: true, start: "23:00", end: "07:00", time_zone: "UTC" };
const wait = (ms = 100) => act(() => vi.advanceTimersByTimeAsync(ms));

async function open(Panel: () => React.ReactNode) {
  const page = render(
    <QueryProvider>
      <Toaster />
      <Panel />
    </QueryProvider>,
  );
  await wait();
  return page;
}

const control = (name: string) => screen.getByRole("switch", { name });
const isOn = (name: string) => control(name).getAttribute("aria-checked") === "true";
const time = (name: string) => screen.getByLabelText<HTMLInputElement>(name);
const pause = () =>
  screen.getByRole("combobox", { name: "Pause popups" }).querySelector("[data-slot=select-value]")
    ?.textContent;

async function pickPause(name: string) {
  fireEvent.click(screen.getByRole("combobox", { name: "Pause popups" }));
  await wait();
  const option = screen.getByRole("option", { name });
  fireEvent.pointerDown(option);
  fireEvent.click(option);
  await wait(500);
}

beforeEach(() => {
  vi.useFakeTimers();
  document.cookie = "csrftoken=token";
  Object.assign(server, {
    isFailing: false,
    clockAheadMs: 0,
    asked: 0,
    saved: [],
    settings: {
      groups: [],
      pause: { is_paused: false, until: null },
      quiet_hours: { ...NIGHT },
      hide_details: false,
    },
  });
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});
afterAll(() => {
  vi.unstubAllGlobals();
});

it("saves hidden details, and still has them after a reload", async () => {
  const { unmount } = await open(PopupSettingsContainer);
  expect(isOn("Hide details in popups")).toBe(false);
  fireEvent.click(control("Hide details in popups"));
  await wait();
  expect(server.saved).toEqual([{ hide_details: true }]);
  unmount();
  await open(PopupSettingsContainer);
  expect(isOn("Hide details in popups")).toBe(true);
});

it("turns a switch back with a message when saving fails", async () => {
  await open(PopupSettingsContainer);
  server.isFailing = true;
  fireEvent.click(control("Hide details in popups"));
  await wait();
  expect(isOn("Hide details in popups")).toBe(false);
  expect(screen.getAllByText("We couldn't save that. Try again.").length).toBeGreaterThan(0);
});

it("shows a timed pause until it is over, without a reload", async () => {
  await open(PopupTimesContainer);
  expect(pause()).toBe("Not paused");
  await pickPause("For 1 hour");
  expect(pause()).toMatch(/^Until /);
  await wait(3_590_000);
  expect(pause()).toMatch(/^Until /);
  await wait(12_000); // it asks the server a second after the end
  expect(pause()).toBe("Not paused");
});

it("leaves it to the server whether a pause is over, and asks only once", async () => {
  server.clockAheadMs = 600_000;
  server.settings.pause = { is_paused: true, until: new Date(Date.now() + 60_000).toISOString() };
  await open(PopupTimesContainer);
  expect(server.asked).toBe(1);
  await wait(300_000);
  expect(pause()).toMatch(/^Until /);
  expect(server.asked).toBe(2);
});

it("pauses until turned back on", async () => {
  await open(PopupTimesContainer);
  await pickPause("Until turned back on");
  expect(pause()).toBe("Paused");
  await pickPause("Not paused");
  expect(pause()).toBe("Not paused");
  expect(server.saved).toEqual([{ pause: "until_on" }, { pause: "off" }]);
});

it("shows the times only while quiet hours are on, and saves this browser's time zone", async () => {
  server.settings.quiet_hours = { ...NIGHT, is_on: false };
  await open(PopupTimesContainer);
  expect(screen.queryByLabelText("From")).toBeNull();
  fireEvent.click(control("Quiet hours"));
  await wait();
  expect([time("From").value, time("to").value]).toEqual(["23:00", "07:00"]);
  expect(server.saved).toEqual([{ quiet_hours: { ...NIGHT, time_zone: TIME_ZONE } }]);
});

it("saves a time once, when the field is left", async () => {
  await open(PopupTimesContainer);
  fireEvent.change(time("From"), { target: { value: "02:00" } });
  fireEvent.change(time("From"), { target: { value: "22:00" } });
  expect(server.saved).toEqual([]);
  fireEvent.blur(time("From"));
  await wait(3000);
  expect(server.saved).toEqual([
    { quiet_hours: { ...NIGHT, start: "22:00", time_zone: TIME_ZONE } },
  ]);
  expect(time("From").value).toBe("22:00");
});

it("saves a time a moment later when the field isn't left", async () => {
  await open(PopupTimesContainer);
  fireEvent.change(time("to"), { target: { value: "08:15" } });
  await wait(1500);
  expect(server.saved).toHaveLength(1);
  expect(time("to").value).toBe("08:15");
});

it("puts the old time back when saving fails", async () => {
  await open(PopupTimesContainer);
  server.isFailing = true;
  fireEvent.change(time("to"), { target: { value: "08:15" } });
  await wait(1500);
  expect(time("to").value).toBe("07:00");
});

it("explains equal times instead of saving them, and ignores an empty one", async () => {
  await open(PopupTimesContainer);
  fireEvent.change(time("to"), { target: { value: "23:00" } });
  fireEvent.blur(time("to"));
  await wait(3000);
  expect(screen.getByText("Pick two different times.")).toBeTruthy();
  expect(time("to").getAttribute("aria-invalid")).toBe("true");
  fireEvent.change(time("to"), { target: { value: "" } });
  expect(screen.queryByText("Pick two different times.")).toBeNull();
  fireEvent.blur(time("to"));
  await wait(3000);
  expect(time("to").value).toBe("07:00");
  expect(server.saved).toEqual([]);
});
