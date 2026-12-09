"use client";

import { useState, useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { PostItem } from "../model/feed-types";
import { deletePost, togglePostShard, updatePost, votePostPoll } from "../api/feed-api";

type FeedCache = { items: PostItem[] };

export function usePostActions(post: PostItem) {
  const queryClient = useQueryClient();

  const [sharded, setSharded] = useState(Boolean(post.isSharded));
  const [shardsCount, setShardsCount] = useState(post.likesCount);
  const [isBookmarked, setIsBookmarked] = useState(Boolean(post.isBookmarked));
  const [selectedPollOption, setSelectedPollOption] = useState<string | null>(
    post.userVoteOptionId ? String(post.userVoteOptionId) : null,
  );
  const [title, setTitle] = useState(post.title || "");
  const [caption, setCaption] = useState(post.caption || "");
  const [isDeleted, setIsDeleted] = useState(false);
  const [isAnimating, setIsAnimating] = useState(false);

  // Re-sync local state when the server copy of the post changes (adjust-state-on-prop-change).
  const syncKey = [
    post.id,
    post.isSharded,
    post.likesCount,
    post.isBookmarked,
    post.userVoteOptionId,
    post.title,
    post.caption,
  ].join("|");
  const [syncedKey, setSyncedKey] = useState(syncKey);
  if (syncedKey !== syncKey) {
    setSyncedKey(syncKey);
    setSharded(Boolean(post.isSharded));
    setShardsCount(post.likesCount);
    setIsBookmarked(Boolean(post.isBookmarked));
    setSelectedPollOption(post.userVoteOptionId ? String(post.userVoteOptionId) : null);
    setTitle(post.title || "");
    setCaption(post.caption || "");
  }

  const syncCache = useCallback(
    (patch: Partial<PostItem>) => {
      queryClient.setQueriesData<FeedCache>({ queryKey: ["feed"] }, (old) => {
        if (!old?.items) return old;
        return {
          ...old,
          items: old.items.map((item: PostItem) =>
            item.id === post.id ? { ...item, ...patch } : item,
          ),
        };
      });
    },
    [queryClient, post.id],
  );

  const toggleShard = useCallback(async () => {
    const prevSharded = sharded;
    const prevCount = shardsCount;
    const nextSharded = !prevSharded;
    const nextCount = nextSharded ? prevCount + 1 : Math.max(0, prevCount - 1);

    setSharded(nextSharded);
    setShardsCount(nextCount);
    if (nextSharded) {
      setIsAnimating(true);
      setTimeout(() => setIsAnimating(false), 600);
    }

    try {
      const res = await togglePostShard(post.id);
      setSharded(res.sharded);
      setShardsCount(res.likes_count);
      syncCache({ isSharded: res.sharded, likesCount: res.likes_count });
    } catch {
      setSharded(prevSharded);
      setShardsCount(prevCount);
    }
  }, [post.id, sharded, shardsCount, syncCache]);

  const toggleBookmark = useCallback(() => {
    const next = !isBookmarked;
    setIsBookmarked(next);
    syncCache({ isBookmarked: next });
  }, [isBookmarked, syncCache]);

  const votePoll = useCallback(
    async (optionId: string) => {
      if (selectedPollOption !== null) return;
      const prev = selectedPollOption;
      setSelectedPollOption(optionId);
      try {
        await votePostPoll(post.id, Number(optionId));
        syncCache({ userVoteOptionId: Number(optionId) });
      } catch {
        setSelectedPollOption(prev);
      }
    },
    [post.id, selectedPollOption, syncCache],
  );

  const editPost = useCallback(
    async (data: { title?: string; caption?: string; is_spoiler?: boolean }) => {
      const updated = await updatePost(post.id, data);
      setTitle(updated.title);
      setCaption(updated.caption);
      syncCache({
        title: updated.title,
        caption: updated.caption,
        spoilerSafeFor: updated.is_spoiler ? updated.spoiler_threshold || "Spoiler" : undefined,
      });
      return updated;
    },
    [post.id, syncCache],
  );

  const removePost = useCallback(async () => {
    await deletePost(post.id);
    setIsDeleted(true);
    queryClient.setQueriesData<FeedCache>({ queryKey: ["feed"] }, (old) => {
      if (!old?.items) return old;
      return {
        ...old,
        items: old.items.filter((item) => item.id !== post.id),
      };
    });
  }, [post.id, queryClient]);

  return {
    sharded,
    shardsCount,
    isBookmarked,
    selectedPollOption,
    title,
    caption,
    isDeleted,
    isAnimating,
    toggleShard,
    toggleBookmark,
    votePoll,
    editPost,
    removePost,
  };
}
