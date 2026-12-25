"use client";

import { useCallback } from "react";
import { useQueryClient, type InfiniteData } from "@tanstack/react-query";
import type { PostShardResult } from "@/features/feed";
import type { ApexGalleryPage } from "../model/apex-types";
import { withShardResult } from "../model/gallery-cache";
import { apexKeys } from "./apex-keys";

/**
 * Keeps cached gallery pages right after a shard is given or taken back anywhere in the app. Sharding
 * is a toggle, so a card showing the old state would undo it on the next click. A post can be cached
 * under several categories and lanes.
 */
export function useRecordGalleryShard() {
  const queryClient = useQueryClient();
  return useCallback(
    (postId: string, result: PostShardResult) => {
      for (const query of queryClient.getQueryCache().findAll({ queryKey: apexKeys.galleries })) {
        queryClient.setQueryData<InfiniteData<ApexGalleryPage, string | null>>(
          query.queryKey,
          (cached) => cached && withShardResult(cached, postId, result),
          { updatedAt: query.state.dataUpdatedAt }, // the rest of the page is no fresher
        );
      }
    },
    [queryClient],
  );
}
