import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { ClanEventPage } from "../model/clan";

export async function fetchClanEvents(slug: string, cursor: string | null): Promise<ClanEventPage> {
  const { data, error, response } = await apiClient.GET("/api/clans/{slug}/events", {
    params: { path: { slug }, query: { cursor: cursor ?? undefined } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}
