"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { deleteProgress, fetchMyProgress, saveProgress } from "../api/tracker-api";

export const MY_PROGRESS_QUERY_KEY = ["tracker", "me", "progress"] as const;

export function useMyProgress(enabled = true) {
  return useQuery({
    queryKey: MY_PROGRESS_QUERY_KEY,
    queryFn: ({ signal }) => fetchMyProgress(signal),
    enabled,
  });
}

export function useUpdateJournalProgress() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: saveProgress,
    onSettled: () => queryClient.invalidateQueries({ queryKey: MY_PROGRESS_QUERY_KEY }),
  });
}

export function useRemoveJournalEntry() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: deleteProgress,
    onSettled: () => queryClient.invalidateQueries({ queryKey: MY_PROGRESS_QUERY_KEY }),
  });
}
