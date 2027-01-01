import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { Progress, SeriesPage } from "../model/series";

/** The first page of matches, best ones first. */
export async function searchSeries(q: string, signal?: AbortSignal): Promise<SeriesPage> {
  const { data, error, response } = await apiClient.GET("/api/tracker/series", {
    params: { query: { q } },
    signal,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export interface ProgressChange {
  seriesId: number;
  unit: number;
}

export async function saveProgress({ seriesId, unit }: ProgressChange): Promise<Progress> {
  const { data, error, response } = await apiClient.PUT("/api/tracker/me/progress/{series_id}", {
    params: { path: { series_id: seriesId } },
    body: { unit },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}
