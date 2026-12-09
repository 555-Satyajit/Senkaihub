"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { newIdempotencyKey } from "@/lib/idempotency";
import { CommentItem, CommentReplyReference, CreateCommentPayload } from "../model/comment-types";
import {
  DELETED_COMMENT_TEXT,
  countComments,
  groupCommentsIntoThreads,
  mapApiComment,
  mergeComments,
  updateCommentInTree,
} from "../model/comment-thread";
import {
  createPostComment,
  deletePostComment,
  fetchPostComments,
  toggleCommentShard,
  updatePostComment,
} from "../api/comment-api";

const PAGE_SIZE = 20;

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof Error && err.message ? err.message : fallback;
}

export function useCommentThread(postId: string) {
  const [comments, setComments] = useState<CommentItem[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(Boolean(postId));
  const [error, setError] = useState<string | null>(null);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState<string | null>(null);
  const [reloadCount, setReloadCount] = useState(0);

  const [activeReply, setActiveReply] = useState<{
    parentCommentId: string;
    reference: CommentReplyReference;
  } | null>(null);

  // One idempotency key per comment draft, reused if that same draft is re-submitted.
  const pendingDraft = useRef<{ signature: string; key: string } | null>(null);
  const votesInFlight = useRef(new Set<string>());

  // Reset when switching posts (adjust-state-on-prop-change); the effect below refetches.
  const [threadPostId, setThreadPostId] = useState(postId);
  if (threadPostId !== postId) {
    setThreadPostId(postId);
    setComments([]);
    setNextCursor(null);
    setIsLoading(Boolean(postId));
    setError(null);
    setLoadMoreError(null);
  }

  useEffect(() => {
    if (!postId) return;
    let cancelled = false;

    fetchPostComments(postId, null, PAGE_SIZE)
      .then((page) => {
        if (cancelled) return;
        setComments(groupCommentsIntoThreads(page.items.map((c) => mapApiComment(postId, c))));
        setNextCursor(page.next_cursor);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(errorMessage(err, "Failed to load comments"));
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [postId, reloadCount]);

  const retry = useCallback(() => {
    setIsLoading(true);
    setError(null);
    setReloadCount((n) => n + 1);
  }, []);

  const loadMore = useCallback(async () => {
    if (!nextCursor || isLoading || isLoadingMore) return;
    setIsLoadingMore(true);
    setLoadMoreError(null);
    try {
      const page = await fetchPostComments(postId, nextCursor, PAGE_SIZE);
      setComments((prev) => mergeComments(prev, page.items.map((c) => mapApiComment(postId, c))));
      setNextCursor(page.next_cursor);
    } catch (err) {
      setLoadMoreError(errorMessage(err, "Failed to load more comments"));
    } finally {
      setIsLoadingMore(false);
    }
  }, [postId, nextCursor, isLoading, isLoadingMore]);

  const clearActiveReply = useCallback(() => {
    setActiveReply(null);
  }, []);

  const setReplyTarget = useCallback((parentCommentId: string, reference: CommentReplyReference) => {
    setActiveReply({ parentCommentId, reference });
  }, []);

  const handleVote = useCallback(async (commentId: string, _direction: "up" | "down") => {
    if (votesInFlight.current.has(commentId)) return;
    votesInFlight.current.add(commentId);

    const snapshot: { value: Pick<CommentItem, "userVote" | "shardsCount"> | null } = { value: null };
    setComments((prev) =>
      updateCommentInTree(prev, commentId, (item) => {
        snapshot.value = { userVote: item.userVote, shardsCount: item.shardsCount };
        const nextUp = item.userVote !== "up";
        return {
          ...item,
          userVote: nextUp ? "up" : null,
          shardsCount: nextUp ? item.shardsCount + 1 : Math.max(0, item.shardsCount - 1),
        };
      }),
    );

    try {
      const res = await toggleCommentShard(Number(commentId));
      setComments((prev) =>
        updateCommentInTree(prev, commentId, (item) => ({
          ...item,
          userVote: res.sharded ? "up" : null,
          shardsCount: res.likes_count,
        })),
      );
    } catch {
      const restore = snapshot.value;
      if (restore) {
        setComments((prev) =>
          updateCommentInTree(prev, commentId, (item) => ({ ...item, ...restore })),
        );
      }
    } finally {
      votesInFlight.current.delete(commentId);
    }
  }, []);

  /** Throws on failure so the input can keep the user's text and show the error. */
  const addComment = useCallback(
    async (payload: CreateCommentPayload) => {
      const replyToId = payload.replyTo?.id ? Number(payload.replyTo.id) : null;
      const signature = `${replyToId ?? ""}|${payload.content}`;
      if (pendingDraft.current?.signature !== signature) {
        pendingDraft.current = { signature, key: newIdempotencyKey() };
      }
      const created = await createPostComment(
        postId,
        payload.content,
        replyToId,
        pendingDraft.current.key,
      );
      pendingDraft.current = null;
      setComments((prev) => mergeComments(prev, [mapApiComment(postId, created)]));
      setActiveReply(null);
    },
    [postId],
  );

  /** Throws on failure (e.g. 403 after the 15-minute edit window). */
  const editComment = useCallback(
    async (commentId: string, newContent: string) => {
      const updated = mapApiComment(postId, await updatePostComment(Number(commentId), newContent));
      setComments((prev) => updateCommentInTree(prev, commentId, () => updated));
    },
    [postId],
  );

  /** Throws on failure. */
  const deleteComment = useCallback(async (commentId: string) => {
    await deletePostComment(Number(commentId));
    setComments((prev) =>
      updateCommentInTree(prev, commentId, (item) => ({ ...item, content: DELETED_COMMENT_TEXT })),
    );
  }, []);

  const togglePinComment = useCallback((commentId: string) => {
    setComments((prev) =>
      prev.map((item) => ({
        ...item,
        isPinned: item.id === commentId ? !item.isPinned : false,
      })),
    );
  }, []);

  return {
    comments,
    loadedCount: countComments(comments),
    activeReply,
    setReplyTarget,
    clearActiveReply,
    handleVote,
    addComment,
    editComment,
    deleteComment,
    togglePinComment,
    isLoading,
    error,
    retry,
    hasMore: nextCursor !== null,
    isLoadingMore,
    loadMoreError,
    loadMore,
  };
}
