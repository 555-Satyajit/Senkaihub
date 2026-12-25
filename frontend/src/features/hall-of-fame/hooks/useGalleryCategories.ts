"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchGalleryCategories } from "../api/apex-api";
import { apexKeys } from "./apex-keys";

/** The categories whose posts can enter the Art Gallery. */
export function useGalleryCategories({ enabled = true }: { enabled?: boolean } = {}) {
  const { data, error, isPending, refetch } = useQuery({
    queryKey: apexKeys.galleryCategories,
    queryFn: fetchGalleryCategories,
    enabled,
    staleTime: 5 * 60_000, // the server caches categories for as long
  });
  return {
    categories: data ?? [],
    isLoading: isPending,
    error: data ? null : (error?.message ?? null),
    retry: () => void refetch(),
  };
}
