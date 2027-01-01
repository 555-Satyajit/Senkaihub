"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchPinnedPosts, removePostFromClan, setPostPinned } from "../api/clan-posts-api";
import { clanKeys } from "./clan-keys";
import { useClanMutation } from "./use-clan-actions";
import { retryClanQuery } from "./use-clans";

export function usePinnedPosts(slug: string) {
  return useQuery({
    queryKey: clanKeys.pinned(slug),
    queryFn: () => fetchPinnedPosts(slug),
    staleTime: 15_000,
    retry: retryClanQuery,
  });
}

export const usePinPost = (slug: string) =>
  useClanMutation(({ postId, pinned }: { postId: string; pinned: boolean }) =>
    setPostPinned(slug, postId, pinned),
  );

export const useRemoveClanPost = (slug: string) =>
  useClanMutation((postId: string) => removePostFromClan(slug, postId));
