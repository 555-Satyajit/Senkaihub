"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { toast } from "@/components/ui/toast";
import { blockUser, fetchBlockedAccounts, unblockUser } from "../api/blocks-api";
import { privacyErrorMessage } from "../model/privacy-errors";

const blocksKey = (username: string) => ["privacy", "blocks", username] as const;

export function useBlockedAccounts() {
  const { user } = useCurrentUser();
  return useQuery({
    queryKey: blocksKey(user?.username ?? ""),
    queryFn: fetchBlockedAccounts,
    enabled: user !== null,
    staleTime: 60_000,
  });
}

/** A block changes what nearly every list may show, so all of them are fetched again. */
function useBlockChange(change: (username: string) => Promise<void>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: change,
    onSuccess: () => queryClient.invalidateQueries(),
  });
}

export const useBlockUser = () => useBlockChange(blockUser);
export const useUnblockUser = () => useBlockChange(unblockUser);

/** Runs a change and says how it went. Resolves to whether it worked. */
export async function runPrivacyAction(
  action: () => Promise<unknown>,
  done: string,
): Promise<boolean> {
  try {
    await action();
  } catch (error) {
    toast.add({ type: "error", title: privacyErrorMessage(error) });
    return false;
  }
  toast.add({ type: "success", title: done });
  return true;
}
