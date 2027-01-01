import { mapApiPostToPostItem, type PostItem } from "@/features/feed";
import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { ClanVault, LockedPosts } from "../model/clan";

export interface VaultPostsPage {
  posts: PostItem[];
  /** All there is to know about the other posts: how many open after which episode or chapter. */
  locked: LockedPosts[];
  nextCursor: string | null;
}

export async function fetchClanVaults(slug: string): Promise<ClanVault[]> {
  const { data, error, response } = await apiClient.GET("/api/clans/{slug}/vaults", {
    params: { path: { slug } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchVaultPosts(
  slug: string,
  vaultId: number,
  cursor: string | null,
  signal?: AbortSignal,
): Promise<VaultPostsPage> {
  const { data, error, response } = await apiClient.GET("/api/clans/{slug}/vaults/{vault_id}/posts", {
    params: { path: { slug, vault_id: vaultId }, query: { cursor: cursor ?? undefined } },
    signal,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return {
    posts: data.items.map(mapApiPostToPostItem),
    locked: data.locked,
    nextCursor: data.next_cursor ?? null,
  };
}

export async function createClanVault(slug: string, seriesId: number): Promise<ClanVault> {
  const { data, error, response } = await apiClient.POST("/api/clans/{slug}/vaults", {
    params: { path: { slug } },
    body: { series_id: seriesId },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function archiveClanVault(slug: string, vaultId: number): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/clans/{slug}/vaults/{vault_id}", {
    params: { path: { slug, vault_id: vaultId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
