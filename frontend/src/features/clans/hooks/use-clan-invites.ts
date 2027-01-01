"use client";

import { useQuery } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import {
  acceptInvite,
  createClanInvite,
  declineInvite,
  fetchClanInvites,
  fetchInvite,
  revokeClanInvite,
} from "../api/clan-invites-api";
import type { ClanInviteInput } from "../model/clan";
import { clanKeys } from "./clan-keys";
import { useClanMutation } from "./use-clan-actions";
import { retryClanQuery } from "./use-clans";

export function useClanInvites(slug: string) {
  return useQuery({
    queryKey: clanKeys.invites(slug),
    queryFn: () => fetchClanInvites(slug),
    retry: retryClanQuery,
  });
}

export const useCreateInvite = (slug: string) =>
  useClanMutation((input: ClanInviteInput) => createClanInvite(slug, input));
export const useRevokeInvite = (slug: string) =>
  useClanMutation((inviteId: number) => revokeClanInvite(slug, inviteId));

/** Somebody's view of one invite. It depends on who asks, so it is kept per account. */
export function useInvite(code: string) {
  const { user } = useCurrentUser();
  return useQuery({
    queryKey: clanKeys.invite(code, user?.username ?? ""),
    queryFn: () => fetchInvite(code),
    retry: retryClanQuery,
  });
}

export const useAcceptInvite = (code: string) =>
  useClanMutation<void, unknown>(() => acceptInvite(code));
export const useDeclineInvite = (code: string) =>
  useClanMutation<void, void>(() => declineInvite(code));
