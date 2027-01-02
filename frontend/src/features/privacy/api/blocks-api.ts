import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

export type Person = components["schemas"]["PersonOut"];

export async function fetchBlockedAccounts(): Promise<Person[]> {
  const { data, error, response } = await apiClient.GET("/api/users/me/blocks");
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function blockUser(username: string): Promise<void> {
  const { error, response } = await apiClient.POST("/api/users/{username}/block", {
    params: { path: { username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function unblockUser(username: string): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/users/{username}/block", {
    params: { path: { username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
