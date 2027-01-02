// @vitest-environment happy-dom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterAll, afterEach, beforeEach, expect, it, vi } from "vitest";
import { QueryProvider } from "@/providers/query-provider";
import { OnboardingContainer } from "./OnboardingContainer";

const router = vi.hoisted(() => ({ replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  useSearchParams: () => new URLSearchParams("next=/clans"),
}));

const server = vi.hoisted(() => {
  const state = {
    user: null as object | null,
    answer: { status: 200, body: {} as object },
    sent: [] as { path: string; body: Record<string, unknown> }[],
  };
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const request = input instanceof Request ? input : new Request(input);
    const { pathname } = new URL(request.url);
    if (pathname === "/api/users/me") {
      return Response.json(state.user ?? {}, { status: state.user ? 200 : 401 });
    }
    if (pathname === "/api/users/username-availability") return Response.json({ available: true });
    const body = request.method === "POST" && request.body ? await request.json() : {};
    state.sent.push({ path: pathname, body });
    if (pathname === "/api/users/logout") {
      state.user = null;
      return new Response(null, { status: 204 });
    }
    if (state.answer.status === 403) state.user = null; // the server ends the session
    return Response.json(state.answer.body, { status: state.answer.status });
  });
  return state;
});

const NEWCOMER = { id: 1, username: "rin", email: "rin@example.com", needs_onboarding: true };
const OLDER = { ...NEWCOMER, needs_only_date_of_birth: true };
const DONE = { ...NEWCOMER, needs_onboarding: false, needs_only_date_of_birth: false };

async function pick(name: string, option: string) {
  fireEvent.click(await screen.findByRole("combobox", { name }));
  const item = await screen.findByRole("option", { name: option });
  fireEvent.pointerDown(item);
  fireEvent.click(item);
  await waitFor(() => expect(screen.queryByRole("listbox")).toBeNull());
}

async function giveDate() {
  await pick("Month", "January");
  await pick("Day", "2");
  await pick("Year", "2011");
}

// The input inside the label: happy-dom would count a click on the box itself twice.
function acceptTerms() {
  const input = document.querySelector<HTMLInputElement>("input[name=acceptTerms]");
  if (input) fireEvent.click(input);
  expect(screen.getByRole("checkbox").getAttribute("aria-checked")).toBe("true");
}

const open = () => render(<OnboardingContainer />, { wrapper: QueryProvider });
const submit = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

beforeEach(() => {
  document.cookie = "csrftoken=token";
  router.replace.mockClear();
  Object.assign(server, { user: NEWCOMER, answer: { status: 200, body: DONE }, sent: [] });
});
afterEach(cleanup);
afterAll(() => {
  vi.unstubAllGlobals();
});

it("signs up with the date, and gives no hint about the age that passes", async () => {
  open();
  await giveDate();
  expect(document.body.textContent).not.toMatch(/\b16\b.*(old|age)|at least/);
  acceptTerms();
  submit("Finish setup");
  await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/clans"));
  expect(server.sent[0].path).toBe("/api/users/me/onboarding");
  expect(server.sent[0].body.date_of_birth).toBe("2011-01-02");
});

it("asks for a complete date before it sends anything", async () => {
  open();
  await pick("Month", "January");
  acceptTerms();
  submit("Finish setup");
  expect(await screen.findByText("Choose a month, a day and a year.")).toBeTruthy();
  expect(document.activeElement).toBe(screen.getByRole("combobox", { name: "Month" }));
  expect(server.sent).toEqual([]);
});

it("explains a refusal instead of going to the login page", async () => {
  const message = "You must be at least 16.";
  server.answer = { status: 403, body: { code: "under_minimum_age", message } };
  open();
  await giveDate();
  acceptTerms();
  submit("Finish setup");
  expect((await screen.findByRole("alert")).textContent).toContain(message);
  expect(screen.queryByText(/Is the date wrong/)).toBeNull();
  expect(screen.getByText("Back to Sign In").getAttribute("href")).toBe("/login");
  expect(router.replace).not.toHaveBeenCalled();
});

it("asks an older account only for the date", async () => {
  server.user = OLDER;
  open();
  await giveDate();
  expect(screen.queryByText("Choose avatar")).toBeNull();
  submit("Continue");
  await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/clans"));
  expect(server.sent).toEqual([
    { path: "/api/users/me/date-of-birth", body: { date_of_birth: "2011-01-02" } },
  ]);
});

it("tells the owner of a locked account where to write", async () => {
  server.user = OLDER;
  server.answer = { status: 403, body: { code: "account_locked", message: "Locked." } };
  open();
  await giveDate();
  submit("Continue");
  expect((await screen.findByRole("alert")).textContent).toContain("Is the date wrong?");
  expect(router.replace).not.toHaveBeenCalled();
});

const DELETED = { ...DONE, needs_onboarding: true, erased_from: "2027-02-01T12:00:00Z" };

it("offers to keep an account that waits to be erased", async () => {
  server.user = DELETED;
  open();
  const title = "Your account will be erased on 1 February";
  expect(await screen.findByRole("heading", { name: title })).toBeTruthy();
  expect(screen.queryByText("Choose avatar")).toBeNull();
  submit("Keep my account");
  await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/clans"));
  expect(server.sent[0].path).toBe("/api/users/me/deletion");
});

it("says when it is too late to keep it", async () => {
  server.user = DELETED;
  const message = "The 30 days to keep this account are over.";
  server.answer = { status: 409, body: { code: "deletion_final", message } };
  open();
  fireEvent.click(await screen.findByRole("button", { name: "Keep my account" }));
  expect((await screen.findByRole("alert")).textContent).toBe(message);
});

it("leaves an account to be erased by logging out", async () => {
  server.user = DELETED;
  open();
  fireEvent.click(await screen.findByRole("button", { name: "Log out" }));
  await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
  expect(server.sent.map(({ path }) => path)).toEqual(["/api/users/logout"]);
});
