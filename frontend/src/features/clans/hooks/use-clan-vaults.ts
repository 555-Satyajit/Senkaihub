"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { allNotificationsKey } from "@/features/notifications";
import { useSaveProgress } from "@/features/tracker";
import { ApiRequestError } from "@/lib/api/errors";
import { archiveClanVault, createClanVault, fetchClanVaults } from "../api/clan-vaults-api";
import { clanKeys } from "./clan-keys";
import { useClanMutation } from "./use-clan-actions";
import { retryClanQuery } from "./use-clans";

/** The clan's open vaults, with the viewer's own progress. For its members only. */
export function useClanVaults(slug: string, isEnabled = true) {
  const { user, isLoading } = useCurrentUser();
  return useQuery({
    queryKey: clanKeys.vaults(slug, user?.username ?? ""),
    queryFn: () => fetchClanVaults(slug),
    enabled: isEnabled && !isLoading,
    staleTime: 0, // opening a page always asks: others post, and progress changes elsewhere
    retry: retryClanQuery,
  });
}

/** One open vault. `isMissing`: it was archived, or the viewer isn't in the clan. */
export function useClanVault(slug: string, vaultId: number | null, isEnabled = true) {
  const query = useClanVaults(slug, isEnabled && vaultId !== null);
  const vault = query.data?.find(({ id }) => id === vaultId) ?? null;
  const isNotFound = query.error instanceof ApiRequestError && query.error.status === 404;
  return {
    // After a 404 the last answer no longer holds.
    vault: isNotFound ? null : vault,
    isMissing: vaultId === null || isNotFound || (query.data !== undefined && !vault),
    /** It couldn't be found out. */
    error: query.data || isNotFound ? null : query.error,
    retry: () => void query.refetch(),
  };
}

export const useCreateVault = (slug: string) =>
  useClanMutation((seriesId: number) => createClanVault(slug, seriesId));

/** The vault is gone afterwards, so its open page isn't asked for again. */
export function useArchiveVault(slug: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (vaultId: number) => archiveClanVault(slug, vaultId),
    onSettled: (_data, error) =>
      queryClient.invalidateQueries({
        queryKey: clanKeys.all,
        refetchType: error ? "active" : "none",
      }),
  });
}

/**
 * Saves how far the viewer is in a vault's series. Going down takes the posts that are locked
 * again out of memory instead of marking them as old: they must not come back on screen, not even
 * while the list loads or when loading it fails.
 */
export function useVaultProgress(fromUnit: number) {
  const queryClient = useQueryClient();
  return useSaveProgress(async ({ unit }) => {
    if (unit < fromUnit) {
      for (const queryKey of [clanKeys.allVaultPosts, allNotificationsKey]) {
        await queryClient.cancelQueries({ queryKey }); // an answer under way is from before
        for (const query of queryClient.getQueryCache().findAll({ queryKey })) query.reset();
      }
    }
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: clanKeys.all }),
      queryClient.invalidateQueries({ queryKey: allNotificationsKey }),
    ]);
  });
}

/** After a list import. Progress only goes up in one, so nothing has to leave the cache. */
export function useRefreshAfterImport() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: clanKeys.all }),
      queryClient.invalidateQueries({ queryKey: allNotificationsKey }),
    ]);
}
