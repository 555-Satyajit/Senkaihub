import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

/** One of your own links, verification code included. */
export type ArtistLink = components["schemas"]["ArtistLinkOut"];

export async function fetchMyArtistLinks(): Promise<ArtistLink[]> {
  const { data, error, response } = await apiClient.GET("/api/users/me/artist-links");
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function addArtistLink(profileUrl: string): Promise<ArtistLink> {
  const { data, error, response } = await apiClient.POST("/api/users/me/artist-links", {
    body: { profile_url: profileUrl },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function deleteArtistLink(linkId: number): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/users/me/artist-links/{link_id}", {
    params: { path: { link_id: linkId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
