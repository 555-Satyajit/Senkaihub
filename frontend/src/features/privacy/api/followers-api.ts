import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

export type PersonPage = components["schemas"]["PersonPageOut"];

const pageParams = (cursor: string | null) => ({ params: { query: cursor ? { cursor } : {} } });

export async function fetchFollowRequests(cursor: string | null): Promise<PersonPage> {
  const { data, error, response } = await apiClient.GET(
    "/api/users/me/follow-requests",
    pageParams(cursor),
  );
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchFollowers(cursor: string | null): Promise<PersonPage> {
  const { data, error, response } = await apiClient.GET(
    "/api/users/me/followers",
    pageParams(cursor),
  );
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function acceptFollowRequest(username: string): Promise<void> {
  const { error, response } = await apiClient.POST(
    "/api/users/me/follow-requests/{username}/accept",
    { params: { path: { username } } },
  );
  if (error) throw new ApiRequestError(response.status, error);
}

export async function declineFollowRequest(username: string): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/users/me/follow-requests/{username}", {
    params: { path: { username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function removeFollower(username: string): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/users/me/followers/{username}", {
    params: { path: { username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
