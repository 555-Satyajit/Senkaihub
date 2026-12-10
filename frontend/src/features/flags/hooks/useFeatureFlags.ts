"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchFeatureFlags, type FeatureFlagsMap } from "../api/flagsApi";

export function useFeatureFlags() {
  return useQuery<FeatureFlagsMap>({
    queryKey: ["feature-flags"],
    queryFn: fetchFeatureFlags,
    staleTime: 60_000,
    retry: 1,
  });
}

export function useFeatureFlag(key: string): boolean {
  const { data } = useFeatureFlags();
  if (!data) return true;
  return data[key] ?? true;
}
