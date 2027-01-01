"use client";

import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";
import { toast } from "@/components/ui/toast";
import {
  acceptClanApplication,
  banFromClan,
  cancelClanApplication,
  changeClanRole,
  disbandClan,
  fetchClanApplications,
  fetchClanBans,
  joinClan,
  kickClanMember,
  leaveClan,
  rejectClanApplication,
  transferClan,
  unbanFromClan,
  updateClan,
} from "../api/clans-api";
import type { AssignableRole, ClanUpdatePayload } from "../model/clan";
import { clanErrorMessage, isOutdatedClanError } from "../model/clan-errors";
import { clanKeys } from "./clan-keys";
import { retryClanQuery } from "./use-clans";

/**
 * A change to a clan. Everything about clans is fetched again afterwards, also after a refusal:
 * that usually means somebody else acted first. The mutation ends when the page is up to date.
 */
export function useClanMutation<Input, Result>(mutationFn: (input: Input) => Promise<Result>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: clanKeys.all }),
  });
}

export const useJoinClan = (slug: string) =>
  useClanMutation((message: string) => joinClan(slug, message));
export const useCancelApplication = (slug: string) =>
  useClanMutation<void, void>(() => cancelClanApplication(slug));
export const useUpdateClan = (slug: string) =>
  useClanMutation((payload: ClanUpdatePayload) => updateClan(slug, payload));
export const useAnswerApplication = (slug: string) =>
  useClanMutation(({ id, accept }: { id: number; accept: boolean }) =>
    accept ? acceptClanApplication(slug, id) : rejectClanApplication(slug, id),
  );
export const useChangeRole = (slug: string) =>
  useClanMutation(({ username, role }: { username: string; role: AssignableRole }) =>
    changeClanRole(slug, username, role),
  );
export const useKickMember = (slug: string) =>
  useClanMutation((username: string) => kickClanMember(slug, username));
export const useBanMember = (slug: string) =>
  useClanMutation(({ username, reason }: { username: string; reason: string }) =>
    banFromClan(slug, username, reason),
  );
export const useUnbanMember = (slug: string) =>
  useClanMutation((username: string) => unbanFromClan(slug, username));
export const useTransferClan = (slug: string) =>
  useClanMutation((username: string) => transferClan(slug, username));

/** What somebody could read as a member must not stay in memory once they aren't one. */
function forgetChat(queryClient: QueryClient) {
  queryClient.removeQueries({ queryKey: clanKeys.allChatRooms });
  queryClient.removeQueries({ queryKey: clanKeys.allChatMessages });
}

export function useLeaveClan(slug: string) {
  const queryClient = useQueryClient();
  return useClanMutation<void, void>(async () => {
    await leaveClan(slug);
    forgetChat(queryClient);
  });
}

/** The clan is gone afterwards, so its open page isn't asked for again. */
export function useDisbandClan(slug: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (confirmName: string) => disbandClan(slug, confirmName),
    onSuccess: () => forgetChat(queryClient),
    onSettled: (_data, error) =>
      queryClient.invalidateQueries({
        queryKey: clanKeys.all,
        refetchType: error ? "active" : "none",
      }),
  });
}

/**
 * Runs a change and says how it went. Resolves to false when trying again could help, so a dialog
 * knows to stay open.
 */
export async function runClanAction(
  action: () => Promise<unknown>,
  done: string,
  overrides?: Record<string, string>,
): Promise<boolean> {
  try {
    await action();
    toast.add({ type: "success", title: done });
    return true;
  } catch (error) {
    toast.add({ type: "error", title: clanErrorMessage(error, overrides) });
    return isOutdatedClanError(error);
  }
}

export function useClanApplications(slug: string) {
  return useInfiniteQuery({
    queryKey: clanKeys.applications(slug),
    queryFn: ({ pageParam }) => fetchClanApplications(slug, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor,
    retry: retryClanQuery,
  });
}

export function useClanBans(slug: string) {
  return useQuery({
    queryKey: clanKeys.bans(slug),
    queryFn: () => fetchClanBans(slug),
    retry: retryClanQuery,
  });
}
