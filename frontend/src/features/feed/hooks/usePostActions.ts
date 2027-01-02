"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { PostItem, PostPoll } from "../model/feed-types";
import { applyPollVoteResult } from "../model/poll";
import {
  deletePost,
  togglePostBookmark,
  togglePostShard,
  updatePost,
  votePostPoll,
} from "../api/feed-api";

export interface PostActionCallbacks {
  /** Called with the saved post after an edit, so lists holding the post can update it. */
  onUpdated?: (post: PostItem) => void;
  /** Called after a successful delete, so lists can drop the post. */
  onRemoved?: (postId: string) => void;
  /** Called with the server's answer after a shard toggle, so cached lists can keep it. */
  onSharded?: (postId: string, result: PostShardResult) => void;
  /** Called with the server's answer after saving the post or removing it from the saved ones. */
  onBookmarked?: (postId: string, isBookmarked: boolean) => void;
}

export interface PostShardResult {
  isSharded: boolean;
  likesCount: number;
}

export function usePostActions(post: PostItem, callbacks: PostActionCallbacks = {}) {
  const { onUpdated, onRemoved, onSharded, onBookmarked } = callbacks;

  const [sharded, setSharded] = useState(Boolean(post.isSharded));
  const [shardsCount, setShardsCount] = useState(post.likesCount);
  const [isBookmarked, setIsBookmarked] = useState(Boolean(post.isBookmarked));
  const [poll, setPoll] = useState<PostPoll | undefined>(post.poll);
  const [selectedPollOption, setSelectedPollOption] = useState<string | null>(
    post.userVoteOptionId ? String(post.userVoteOptionId) : null,
  );
  const [isVoting, setIsVoting] = useState(false);
  const [voteError, setVoteError] = useState<string | null>(null);
  const [title, setTitle] = useState(post.title || "");
  const [caption, setCaption] = useState(post.caption || "");
  const [isDeleted, setIsDeleted] = useState(false);
  const [isAnimating, setIsAnimating] = useState(false);

  const shardInFlight = useRef(false);
  const bookmarkInFlight = useRef(false);
  const animationTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(
    () => () => {
      if (animationTimer.current) clearTimeout(animationTimer.current);
    },
    [],
  );

  // Re-sync local state when the server copy of the post changes (adjust-state-on-prop-change).
  const syncKey = [
    post.id,
    post.isSharded,
    post.likesCount,
    post.isBookmarked,
    post.userVoteOptionId,
    post.poll?.totalVotes,
    post.title,
    post.caption,
  ].join("|");
  const [syncedKey, setSyncedKey] = useState(syncKey);
  if (syncedKey !== syncKey) {
    setSyncedKey(syncKey);
    setSharded(Boolean(post.isSharded));
    setShardsCount(post.likesCount);
    setIsBookmarked(Boolean(post.isBookmarked));
    setPoll(post.poll);
    setSelectedPollOption(post.userVoteOptionId ? String(post.userVoteOptionId) : null);
    setTitle(post.title || "");
    setCaption(post.caption || "");
  }

  const toggleShard = useCallback(async () => {
    if (shardInFlight.current) return;
    shardInFlight.current = true;

    const prevSharded = sharded;
    const prevCount = shardsCount;
    const nextSharded = !prevSharded;
    setSharded(nextSharded);
    setShardsCount(nextSharded ? prevCount + 1 : Math.max(0, prevCount - 1));
    if (nextSharded) {
      setIsAnimating(true);
      if (animationTimer.current) clearTimeout(animationTimer.current);
      animationTimer.current = setTimeout(() => setIsAnimating(false), 600);
    }

    try {
      const res = await togglePostShard(post.id);
      setSharded(res.sharded);
      setShardsCount(res.likes_count);
      onSharded?.(post.id, { isSharded: res.sharded, likesCount: res.likes_count });
    } catch {
      setSharded(prevSharded);
      setShardsCount(prevCount);
    } finally {
      shardInFlight.current = false;
    }
  }, [post.id, sharded, shardsCount, onSharded]);

  /** Optimistic (low-stakes) with rollback if the server rejects it. */
  const toggleBookmark = useCallback(async () => {
    if (bookmarkInFlight.current) return;
    bookmarkInFlight.current = true;
    const prev = isBookmarked;
    setIsBookmarked(!prev);
    try {
      const res = await togglePostBookmark(post.id);
      setIsBookmarked(res.bookmarked);
      onBookmarked?.(post.id, res.bookmarked);
    } catch {
      setIsBookmarked(prev);
    } finally {
      bookmarkInFlight.current = false;
    }
  }, [post.id, isBookmarked, onBookmarked]);

  /** Not optimistic: the server can reject votes, so show a pending state and use its counts. */
  const votePoll = useCallback(
    async (optionId: string) => {
      if (!poll || selectedPollOption !== null || isVoting) return;
      setIsVoting(true);
      setVoteError(null);
      try {
        const res = await votePostPoll(post.id, Number(optionId));
        setPoll((current) => (current ? applyPollVoteResult(current, res) : current));
        setSelectedPollOption(String(res.option_id));
      } catch (err) {
        setVoteError(err instanceof Error && err.message ? err.message : "Could not record your vote.");
      } finally {
        setIsVoting(false);
      }
    },
    [post.id, poll, selectedPollOption, isVoting],
  );

  const editPost = useCallback(
    async (data: { title?: string; caption?: string; is_spoiler?: boolean }) => {
      const updated = await updatePost(post.id, data);
      setTitle(updated.title);
      setCaption(updated.caption);
      onUpdated?.({
        ...post,
        title: updated.title,
        caption: updated.caption,
        spoilerSafeFor: updated.is_spoiler ? updated.spoiler_threshold || "Spoiler" : undefined,
      });
      return updated;
    },
    [post, onUpdated],
  );

  const removePost = useCallback(async () => {
    await deletePost(post.id);
    setIsDeleted(true);
    onRemoved?.(post.id);
  }, [post.id, onRemoved]);

  return {
    sharded,
    shardsCount,
    isBookmarked,
    poll,
    selectedPollOption,
    isVoting,
    voteError,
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
