"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchPostCategories } from "../api/create-post-api";

export function usePostCategories() {
  return useQuery({
    queryKey: ["post-categories"],
    queryFn: fetchPostCategories,
    staleTime: 5 * 60_000,
  });
}
