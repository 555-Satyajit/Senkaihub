import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { Progress, SeriesDetail, SeriesKind, SeriesPage } from "../model/series";

export interface SeriesSearchParams {
  q?: string;
  kind?: SeriesKind | null;
  cursor?: string | null;
}

/** Searches the catalogue, exact matches first. Supports kind filter and cursor pagination. */
export async function searchSeries(
  qOrParams: string | SeriesSearchParams,
  signal?: AbortSignal,
): Promise<SeriesPage> {
  const params = typeof qOrParams === "string" ? { q: qOrParams } : qOrParams;
  const { data, error, response } = await apiClient.GET("/api/tracker/series", {
    params: {
      query: {
        q: params.q ?? "",
        ...(params.kind ? { kind: params.kind } : {}),
        ...(params.cursor ? { cursor: params.cursor } : {}),
      },
    },
    signal,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** Fetches one series' full detail record (synopsis, banner, trailer, relations). */
export async function fetchSeriesDetail(
  seriesId: number,
  signal?: AbortSignal,
): Promise<SeriesDetail> {
  const { data, error, response } = await apiClient.GET("/api/tracker/series/{series_id}", {
    params: { path: { series_id: seriesId } },
    signal,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** Fetches the signed-in user's own progress list (never visible to other users). */
export async function fetchMyProgress(signal?: AbortSignal): Promise<Progress[]> {
  const { data, error, response } = await apiClient.GET("/api/tracker/me/progress", { signal });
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

export async function deleteProgress(seriesId: number): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/tracker/me/progress/{series_id}", {
    params: { path: { series_id: seriesId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
