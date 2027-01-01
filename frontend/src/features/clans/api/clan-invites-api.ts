import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { ClanDetails, ClanInvite, ClanInviteInput, ClanInvitePreview } from "../model/clan";

export async function fetchClanInvites(slug: string): Promise<ClanInvite[]> {
  const { data, error, response } = await apiClient.GET("/api/clans/{slug}/invites", {
    params: { path: { slug } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function createClanInvite(slug: string, body: ClanInviteInput): Promise<ClanInvite> {
  const { data, error, response } = await apiClient.POST("/api/clans/{slug}/invites", {
    params: { path: { slug } },
    body,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function revokeClanInvite(slug: string, inviteId: number): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/clans/{slug}/invites/{invite_id}", {
    params: { path: { slug, invite_id: inviteId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function fetchInvite(code: string): Promise<ClanInvitePreview> {
  const { data, error, response } = await apiClient.GET("/api/clans/invites/{code}", {
    params: { path: { code } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function acceptInvite(code: string): Promise<ClanDetails> {
  const { data, error, response } = await apiClient.POST("/api/clans/invites/{code}/accept", {
    params: { path: { code } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function declineInvite(code: string): Promise<void> {
  const { error, response } = await apiClient.POST("/api/clans/invites/{code}/decline", {
    params: { path: { code } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
