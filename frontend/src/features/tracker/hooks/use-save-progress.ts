"use client";

import { useMutation } from "@tanstack/react-query";
import { saveProgress, type ProgressChange } from "../api/tracker-api";

/**
 * Saves how far somebody is in a series. `onChanged` brings what depends on it up to date, and the
 * mutation ends after that. It also runs after a failure, which may have come after the saving.
 */
export function useSaveProgress(onChanged: (change: ProgressChange) => Promise<unknown>) {
  return useMutation({
    mutationFn: saveProgress,
    onSettled: (_data, _error, change) => onChanged(change),
  });
}
