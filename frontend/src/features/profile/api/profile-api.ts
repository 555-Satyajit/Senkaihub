import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

export type Profile = components["schemas"]["ProfileOut"];
export type ProfileCard = components["schemas"]["ProfileCardOut"];
export type ProfileUpdatePayload = components["schemas"]["ProfileUpdateIn"];

export async function fetchProfile(username: string): Promise<Profile> {
  const { data, error, response } = await apiClient.GET("/api/users/{username}/profile", {
    params: { path: { username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchProfileCard(username: string): Promise<ProfileCard> {
  const { data, error, response } = await apiClient.GET("/api/users/{username}/card", {
    params: { path: { username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function followUser(username: string): Promise<void> {
  const { error, response } = await apiClient.POST("/api/users/{username}/follow", {
    params: { path: { username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function unfollowUser(username: string): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/users/{username}/follow", {
    params: { path: { username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function updateMyProfile(payload: ProfileUpdatePayload): Promise<Profile> {
  const { data, error, response } = await apiClient.PATCH("/api/users/me/profile", {
    body: payload,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}
