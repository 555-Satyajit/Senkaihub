import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { ImportResult, ListOptions, ListRead } from "../model/list-import";

export interface ListReading {
  file: File;
  options: ListOptions;
}

/** What the file holds. The server neither keeps it nor saves anything. */
export async function readList({ file, options }: ListReading): Promise<ListRead> {
  const { data, error, response } = await apiClient.POST("/api/tracker/me/import/read", {
    // The generated type says string for a file; the form below is what is sent.
    body: { file: file.name, default_kind: options.defaultKind },
    bodySerializer: () => {
      const form = new FormData();
      form.set("file", file);
      form.set("default_kind", options.defaultKind);
      for (const name of ["title", "unit", "kind"] as const) {
        if (options[name] !== null) form.set(name, String(options[name]));
      }
      return form;
    },
    headers: { "Content-Type": null }, // the browser adds the form's boundary itself
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export interface ListApplying {
  entries: { series_id: number; unit: number }[];
  isDryRun: boolean;
}

export async function applyList({ entries, isDryRun }: ListApplying): Promise<ImportResult> {
  const { data, error, response } = await apiClient.POST("/api/tracker/me/import", {
    body: { entries, dry_run: isDryRun },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}
