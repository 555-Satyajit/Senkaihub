import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

export type ClanSearchResult = components["schemas"]["ClanCardOut"];
export type SeriesSearchResult = components["schemas"]["SeriesOut"];

/** Searches active clans via the existing live directory endpoint. */
export async function searchClans(q: string, signal?: AbortSignal): Promise<ClanSearchResult[]> {
  const { data, error, response } = await apiClient.GET("/api/clans/", {
    params: { query: { q } },
    signal,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data.items;
}

/** Searches anime & manga series via the existing live tracker endpoint. */
export async function searchSeries(q: string, signal?: AbortSignal): Promise<SeriesSearchResult[]> {
  const { data, error, response } = await apiClient.GET("/api/tracker/series", {
    params: { query: { q } },
    signal,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data.items;
}
