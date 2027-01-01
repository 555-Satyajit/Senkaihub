// @vitest-environment happy-dom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { createClan } from "../api/clans-api";
import { CreateClanContainer } from "./CreateClanContainer";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("../api/clans-api", async (original) => ({
  ...(await original<typeof import("../api/clans-api")>()),
  createClan: vi.fn(() => new Promise(() => {})),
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
