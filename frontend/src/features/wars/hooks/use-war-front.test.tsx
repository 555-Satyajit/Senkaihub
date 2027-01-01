// @vitest-environment happy-dom
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { clanKeys } from "@/features/clans";
import { war } from "../model/test-data";
import { useWarFront } from "./use-war-front";
import { warKeys } from "./war-keys";

const server = vi.hoisted(() => ({ lastResults: null as number | null }));

vi.mock("@/features/auth", async (original) => ({
  ...(await original<object>()),
  useCurrentUser: () => ({ user: null, isLoading: false }),
}));
vi.mock("../api/wars-api", () => ({
  fetchWarFront: async () => ({
    war: war(),
    schedule: {
      server_time: "2027-01-04T12:00:00Z",
      next_opens_at: "2027-01-11T00:00:00Z",
      last_results_war_id: server.lastResults,
    },
  }),
}));

let queryClient: QueryClient;
const others = [warKeys.history("alpha"), warKeys.leaderboard(null, ""), clanKeys.detail("alpha")];
const areOld = () =>
  others.map((queryKey) => queryClient.getQueryState(queryKey)?.isInvalidated);

async function show(lastResults: number | null) {
  server.lastResults = lastResults;
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  const { result } = renderHook(useWarFront, { wrapper });
  await waitFor(() => expect(result.current.data).toBeDefined());
  return async (next: number | null) => {
    server.lastResults = next;
    await act(() => result.current.refetch());
    await waitFor(() =>
      expect(result.current.data?.schedule.last_results_war_id).toBe(next),
    );
  };
}

beforeEach(() => {
  queryClient = new QueryClient();
  for (const queryKey of others) queryClient.setQueryData(queryKey, {});
});

afterEach(() => {
  cleanup();
  queryClient.clear();
});

it("keeps what is there on the first answer and while the results stay the same", async () => {
  const answer = await show(4);
  await answer(4);
  expect(areOld()).toEqual([false, false, false]);
});

it.each([4, null])("refreshes history, standings and clans when results follow %s", async (before) => {
  const answer = await show(before);
  await answer(5);
  await waitFor(() => expect(areOld()).toEqual([true, true, true]));
});
