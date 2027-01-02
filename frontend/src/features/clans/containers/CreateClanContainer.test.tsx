// @vitest-environment happy-dom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import { createClan, fetchClanFocuses } from "../api/clans-api";
import { CreateClanContainer } from "./CreateClanContainer";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("../api/clans-api", async (original) => ({
  ...(await original<typeof import("../api/clans-api")>()),
  createClan: vi.fn(() => new Promise(() => {})),
  fetchClanFocuses: vi.fn(async () => [
    { slug: "art", name: "Art" },
    { slug: "general", name: "General" },
  ]),
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const click = (name: string | RegExp) =>
  act(async () => void fireEvent.click(screen.getByRole("button", { name })));

it("submits once from the single-screen form and disables while creating", async () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <CreateClanContainer onCreated={() => {}} />
    </QueryClientProvider>,
  );
  fireEvent.change(screen.getByLabelText(/name/i), { target: { value: "Night Owls" } });
  fireEvent.change(screen.getByLabelText(/tag/i), { target: { value: "OWL" } });

  await click("Create clan");
  await vi.waitFor(() => expect(createClan).toHaveBeenCalledOnce());
  expect((screen.getByRole("button", { name: /creating/i }) as HTMLButtonElement).disabled).toBe(true);
});

it("shows all four role title inputs directly without a toggle", () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <CreateClanContainer onCreated={() => {}} />
    </QueryClientProvider>,
  );
  expect(screen.getByLabelText(/^leader title$/i)).toBeTruthy();
  expect(screen.getByLabelText(/^co-leader title$/i)).toBeTruthy();
  expect(screen.getByLabelText(/^officer title$/i)).toBeTruthy();
  expect(screen.getByLabelText(/^member title$/i)).toBeTruthy();
});

it("shows the focus tags from the server, with the default one chosen", async () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <CreateClanContainer onCreated={() => {}} />
    </QueryClientProvider>,
  );
  await vi.waitFor(() => expect(screen.getByLabelText("Focus").textContent).toContain("General"));
});

it("says so when the focus tags can't be loaded, and loads them again", async () => {
  vi.mocked(fetchClanFocuses).mockRejectedValueOnce(new ApiRequestError(400, null));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <CreateClanContainer onCreated={() => {}} />
    </QueryClientProvider>,
  );
  await vi.waitFor(() => expect(screen.getByRole("alert").textContent).toContain("couldn't load"));
  await click("Try again");
  await vi.waitFor(() => expect(screen.getByLabelText("Focus").textContent).toContain("General"));
});
