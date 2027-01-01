// @vitest-environment happy-dom
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, expect, it, vi } from "vitest";
import { QueryProvider } from "@/providers/query-provider";
import { usePushDevice, usePushDeviceSync } from "./use-push-device";

const OWNER_KEY = "senkaihub:push-owner";
const ENDPOINT = "https://push.test/old";

/** The server: who is signed in, and which requests fail. */
const server = vi.hoisted(() => {
  const state = { user: null as { id: number } | null, failing: [] as string[], posts: [] as string[] };
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const request = input instanceof Request ? input : new Request(input);
    const { pathname } = new URL(request.url);
    if (state.failing.includes(pathname)) return Response.json({ code: "error" }, { status: 500 });
    if (request.method === "POST") {
      state.posts.push(pathname);
      return new Response(null, { status: 204 });
    }
    if (pathname === "/api/users/me" && !state.user) return Response.json({}, { status: 401 });
    return Response.json(
      {
        "/api/flags/": { flags: {} },
        "/api/users/me": state.user,
        "/api/notifications/push": { is_available: true, public_key: "key" },
      }[pathname] ?? {},
    );
  });
  return state;
});

/** The browser: at most one subscription, which can refuse to end. */
let subscription: object | null;
let canUnsubscribe: boolean;

function subscribe() {
  subscription = {
    endpoint: ENDPOINT,
    toJSON: () => ({ endpoint: ENDPOINT, keys: { p256dh: "p", auth: "a" } }),
    unsubscribe: async () => {
      if (!canUnsubscribe) throw new Error("refused");
      subscription = null;
      return true;
    },
  };
  return subscription;
}

const SAVE = "/api/notifications/push/devices";
const REMOVE = "/api/notifications/push/devices/remove";

beforeEach(() => {
  Object.assign(server, { user: { id: 1 }, failing: [], posts: [] });
  subscription = null;
  canUnsubscribe = true;
  localStorage.clear();
  document.cookie = "csrftoken=token";
  const registration = {
    pushManager: { getSubscription: async () => subscription, subscribe: async () => subscribe() },
  };
  vi.stubGlobal("isSecureContext", true);
  vi.stubGlobal("PushManager", class {});
  vi.stubGlobal("Notification", {
    permission: "granted",
    requestPermission: async () => "granted",
  });
  Object.defineProperty(navigator, "serviceWorker", {
    configurable: true,
    value: {
      register: async () => registration,
      getRegistration: async () => registration,
      ready: Promise.resolve(registration),
    },
  });
});

afterEach(cleanup);
afterAll(() => {
  vi.unstubAllGlobals();
});

const wrapper = QueryProvider;
const turnedOnBy = (userId: number) => {
  subscribe();
  localStorage.setItem(OWNER_KEY, String(userId));
};
const settle = () => act(() => new Promise((resolve) => setTimeout(resolve, 50)));

it("saves the same person's subscription again on load", async () => {
  turnedOnBy(1);
  renderHook(usePushDeviceSync, { wrapper });
  await waitFor(() => expect(server.posts).toEqual([SAVE]));
  expect(subscription).not.toBeNull();
});

it("ends a subscription that somebody else left, and saves nothing", async () => {
  turnedOnBy(2);
  renderHook(usePushDeviceSync, { wrapper });
  await waitFor(() => expect(subscription).toBeNull());
  await settle();
  expect(server.posts).toEqual([]);
});

it("ends it once the session has expired", async () => {
  turnedOnBy(1);
  server.user = null;
  renderHook(usePushDeviceSync, { wrapper });
  await waitFor(() => expect(subscription).toBeNull());
  expect(localStorage.getItem(OWNER_KEY)).toBeNull();
});

it("keeps it when the server can't say who is signed in", async () => {
  turnedOnBy(1);
  server.failing = ["/api/users/me"];
  renderHook(usePushDeviceSync, { wrapper });
  await settle();
  expect(subscription).not.toBeNull();
  expect(localStorage.getItem(OWNER_KEY)).toBe("1");
});

async function showControl(state: "on" | "off") {
  const { result } = renderHook(usePushDevice, { wrapper });
  await waitFor(() => expect(result.current.state).toBe(state));
  return result;
}

it("is off again when the server didn't save the device", async () => {
  server.failing = [SAVE];
  const control = await showControl("off");
  const onError = vi.fn();
  act(() => control.current.turnOn(onError));
  await waitFor(() => expect(onError).toHaveBeenCalledOnce());
  expect(subscription).toBeNull();
  expect(control.current.state).toBe("off");
});

it.each(["the server", "the browser"])("turns off although %s fails", async (failing) => {
  turnedOnBy(1);
  if (failing === "the server") server.failing = [REMOVE];
  else canUnsubscribe = false;
  const control = await showControl("on");
  const onError = vi.fn();
  act(() => control.current.turnOff(onError));
  await waitFor(() => expect(control.current.state).toBe("off"));
  expect(onError).not.toHaveBeenCalled();
});

it("says so when neither could turn it off", async () => {
  turnedOnBy(1);
  server.failing = [REMOVE];
  canUnsubscribe = false;
  const control = await showControl("on");
  const onError = vi.fn();
  act(() => control.current.turnOff(onError));
  await waitFor(() => expect(onError).toHaveBeenCalledOnce());
});
