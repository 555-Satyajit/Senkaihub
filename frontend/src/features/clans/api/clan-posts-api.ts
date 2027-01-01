import { mapApiPostToPostItem, type PostItem } from "@/features/feed";
import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";

export async function fetchPinnedPosts(slug: string): Promise<PostItem[]> {
  const { data, error, response } = await apiClient.GET("/api/clans/{slug}/pinned", {
    params: { path: { slug } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data.map(mapApiPostToPostItem);
}

export async function setPostPinned(slug: string, postId: string, pinned: boolean): Promise<void> {
  const params = { path: { slug, public_id: postId } };
  const { error, response } = pinned
    ? await apiClient.PUT("/api/clans/{slug}/posts/{public_id}/pin", { params })
    : await apiClient.DELETE("/api/clans/{slug}/posts/{public_id}/pin", { params });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function removePostFromClan(slug: string, postId: string): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/clans/{slug}/posts/{public_id}", {
    params: { path: { slug, public_id: postId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
