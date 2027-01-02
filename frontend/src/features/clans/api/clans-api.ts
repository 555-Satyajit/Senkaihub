import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type {
  AssignableRole,
  ClanApplication,
  ClanBan,
  ClanCardData,
  ClanCreatePayload,
  ClanDetails,
  ClanFocus,
  ClanMember,
  ClanUpdatePayload,
  MyClan,
} from "../model/clan";
import type { DirectoryFilters } from "../model/directory-filters";

export interface ClanPage {
  items: ClanCardData[];
  next_cursor: string | null;
}

export interface ClanApplicationPage {
  items: ClanApplication[];
  next_cursor: string | null;
}

export async function fetchClans(
  { q, focus, sort }: DirectoryFilters,
  cursor: string | null,
  signal?: AbortSignal,
): Promise<ClanPage> {
  const { data, error, response } = await apiClient.GET("/api/clans/", {
    params: {
      query: { q: q || undefined, focus: focus ?? undefined, sort, cursor: cursor ?? undefined },
    },
    signal,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** The focus tags to choose from, in the admins' order. */
export async function fetchClanFocuses(): Promise<ClanFocus[]> {
  const { data, error, response } = await apiClient.GET("/api/clans/focuses");
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchMyClan(): Promise<MyClan> {
  const { data, error, response } = await apiClient.GET("/api/clans/me");
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function createClan(payload: ClanCreatePayload): Promise<ClanDetails> {
  const { data, error, response } = await apiClient.POST("/api/clans/", { body: payload });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchClan(slug: string): Promise<ClanDetails> {
  const { data, error, response } = await apiClient.GET("/api/clans/{slug}", {
    params: { path: { slug } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function updateClan(slug: string, payload: ClanUpdatePayload): Promise<ClanDetails> {
  const { data, error, response } = await apiClient.PATCH("/api/clans/{slug}", {
    params: { path: { slug } },
    body: payload,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function disbandClan(slug: string, confirmName: string): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/clans/{slug}", {
    params: { path: { slug } },
    body: { confirm_name: confirmName },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function fetchClanMembers(slug: string): Promise<ClanMember[]> {
  const { data, error, response } = await apiClient.GET("/api/clans/{slug}/members", {
    params: { path: { slug } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** Joins an open clan, or applies to one that reviews applicants. */
export async function joinClan(slug: string, message = ""): Promise<"joined" | "pending"> {
  const { data, error, response } = await apiClient.POST("/api/clans/{slug}/join", {
    params: { path: { slug } },
    body: { message },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data.status;
}

export async function cancelClanApplication(slug: string): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/clans/{slug}/application", {
    params: { path: { slug } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function leaveClan(slug: string): Promise<void> {
  const { error, response } = await apiClient.POST("/api/clans/{slug}/leave", {
    params: { path: { slug } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function fetchClanApplications(
  slug: string,
  cursor: string | null,
): Promise<ClanApplicationPage> {
  const { data, error, response } = await apiClient.GET("/api/clans/{slug}/applications", {
    params: { path: { slug }, query: { cursor: cursor ?? undefined } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function acceptClanApplication(slug: string, applicationId: number): Promise<void> {
  const { error, response } = await apiClient.POST(
    "/api/clans/{slug}/applications/{application_id}/accept",
    { params: { path: { slug, application_id: applicationId } } },
  );
  if (error) throw new ApiRequestError(response.status, error);
}

export async function rejectClanApplication(slug: string, applicationId: number): Promise<void> {
  const { error, response } = await apiClient.POST(
    "/api/clans/{slug}/applications/{application_id}/reject",
    { params: { path: { slug, application_id: applicationId } } },
  );
  if (error) throw new ApiRequestError(response.status, error);
}

export async function changeClanRole(
  slug: string,
  username: string,
  role: AssignableRole,
): Promise<void> {
  const { error, response } = await apiClient.PATCH("/api/clans/{slug}/members/{username}", {
    params: { path: { slug, username } },
    body: { role },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function kickClanMember(slug: string, username: string): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/clans/{slug}/members/{username}", {
    params: { path: { slug, username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function fetchClanBans(slug: string): Promise<ClanBan[]> {
  const { data, error, response } = await apiClient.GET("/api/clans/{slug}/bans", {
    params: { path: { slug } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function banFromClan(slug: string, username: string, reason: string): Promise<void> {
  const { error, response } = await apiClient.POST("/api/clans/{slug}/bans", {
    params: { path: { slug } },
    body: { username, reason },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function unbanFromClan(slug: string, username: string): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/clans/{slug}/bans/{username}", {
    params: { path: { slug, username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function transferClan(slug: string, username: string): Promise<void> {
  const { error, response } = await apiClient.POST("/api/clans/{slug}/transfer", {
    params: { path: { slug } },
    body: { username },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
