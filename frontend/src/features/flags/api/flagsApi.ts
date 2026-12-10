import { API_BASE_URL } from "@/lib/api/client";

export type FeatureFlagsMap = Record<string, boolean>;

interface FlagsResponse {
  flags: FeatureFlagsMap;
}

export async function fetchFeatureFlags(): Promise<FeatureFlagsMap> {
  const res = await fetch(`${API_BASE_URL}/api/flags/`, {
    credentials: "include",
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch feature flags (${res.status})`);
  }
  const data = (await res.json()) as FlagsResponse;
  return data.flags;
}
