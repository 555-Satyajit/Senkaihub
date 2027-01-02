import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

export type DataExport = components["schemas"]["DataExportOut"];

/** The newest one, or null before the first and after it was deleted. */
export async function fetchLatestExport(): Promise<DataExport | null> {
  const { data, error, response } = await apiClient.GET("/api/exports/latest");
  if (error) throw new ApiRequestError(response.status, error);
  return data ?? null;
}

export async function requestExport(): Promise<DataExport> {
  const { data, error, response } = await apiClient.POST("/api/exports/");
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** A link to the file itself. It works for a few minutes, so ask for it when it is needed. */
export async function fetchDownloadLink(exportId: string): Promise<string> {
  const { data, error, response } = await apiClient.GET("/api/exports/{export_id}/link", {
    params: { path: { export_id: exportId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data.url;
}
