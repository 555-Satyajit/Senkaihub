// @vitest-environment happy-dom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { createClan } from "../api/clans-api";
import { CreateClanContainer } from "./CreateClanContainer";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("../api/clans-api", async (original) => ({
  ...(await original<typeof import("../api/clans-api")>()),
  createClan: vi.fn(() => new Promise(() => {})),
}));

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"], now: new Date("2027-01-01") });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const click = (name: string) =>
  act(async () => void fireEvent.click(screen.getByRole("button", { name })));

it("doesn't create the clan when Continue is double-clicked", async () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <CreateClanContainer onCreated={() => {}} />
    </QueryClientProvider>,
  );
  fireEvent.change(screen.getByLabelText(/name/i), { target: { value: "Night Owls" } });
  fireEvent.change(screen.getByLabelText(/tag/i), { target: { value: "OWL" } });
  await click("Continue");
  await screen.findByText(/step 2 of 3/i);

  vi.advanceTimersByTime(2000);
  await click("Continue");
  await screen.findByText(/step 3 of 3/i);
  vi.advanceTimersByTime(200);
  await click("Create clan");
  expect(createClan).not.toHaveBeenCalled();

  vi.advanceTimersByTime(500);
  await click("Create clan");
  await vi.waitFor(() => expect(createClan).toHaveBeenCalledOnce());
});
