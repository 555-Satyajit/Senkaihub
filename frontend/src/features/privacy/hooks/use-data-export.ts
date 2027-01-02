"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { fetchDownloadLink, fetchLatestExport, requestExport } from "../api/export-api";

const exportKey = (username: string) => ["privacy", "export", username] as const;

/** While the file is being built it looks again every few seconds. */
const BUILDING_POLL_MS = 5_000;

export function useDataExport() {
  const { user } = useCurrentUser();
  return useQuery({
    queryKey: exportKey(user?.username ?? ""),
    queryFn: fetchLatestExport,
    enabled: user !== null,
    refetchInterval: (query) =>
      query.state.data?.status === "pending" ? BUILDING_POLL_MS : false,
  });
}

export function useRequestExport() {
  const queryClient = useQueryClient();
  const { user } = useCurrentUser();
  return useMutation({
    mutationFn: requestExport,
    // Also after a refusal: another tab may have asked already.
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: exportKey(user?.username ?? "") }),
  });
}

/** The browser saves the file and stays on the page. */
export function useDownloadExport() {
  return useMutation({
    mutationFn: fetchDownloadLink,
    onSuccess: (url) => window.location.assign(url),
  });
}
