"use client";

import { useMutation } from "@tanstack/react-query";
import { applyList, readList } from "../api/list-import-api";

export const useReadList = () => useMutation({ mutationFn: readList });

/** `onChanged` brings up to date what depends on progress. A dry run changes nothing. */
export function useApplyList(onChanged: () => Promise<unknown>) {
  return useMutation({
    mutationFn: applyList,
    onSettled: (_data, _error, { isDryRun }) => (isDryRun ? undefined : onChanged()),
  });
}
