"use client";

import { useState, useCallback, useEffect } from "react";
import { CommentItem, CommentReplyReference, CreateCommentPayload } from "../model/comment-types";
import {
  ApiThreadComment,
  createPostComment,
  deletePostComment,
  fetchPostComments,
  toggleCommentShard,
  updatePostComment,
} from "../api/comment-api";

function formatTimeAgo(iso: string): string {
  const diffSec = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (diffSec < 60) return "Just now";
  const mins = Math.floor(diffSec / 60);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

function mapApiComment(postId: string, c: ApiThreadComment): CommentItem {
  return {
    id: String(c.id),
    postId,
    author: {
      name: c.author.display_name || c.author.username,
      username: c.author.username,
      avatar: c.author.avatar_url || "",
      clan: "",
    },
    content: c.is_deleted ? "[Comment deleted]" : c.content,
    createdAt: c.created_at,
    timeAgo: formatTimeAgo(c.created_at),
    shardsCount: c.like_count,
    userVote: c.is_sharded ? "up" : null,
    replyTo: c.reply_to
      ? {
          id: String(c.reply_to.id),
          authorUsername: c.reply_to.author_username,
          snippet: c.reply_to.is_deleted ? "[Comment deleted]" : c.reply_to.content,
        }
      : undefined,
    parentId: c.reply_to ? String(c.reply_to.id) : null,
    replies: [],
  };
}

function groupCommentsIntoThreads(flat: CommentItem[]): CommentItem[] {
  const byId = new Map<string, CommentItem>();
  const cloned = flat.map((c) => {
    const copy: CommentItem = { ...c, replies: [] };
    byId.set(copy.id, copy);
    return copy;
  });

  const roots: CommentItem[] = [];
  for (const item of cloned) {
    if (!item.parentId || !byId.has(item.parentId)) {
      roots.push(item);
      continue;
    }
    let root = byId.get(item.parentId)!;
    const seen = new Set<string>([item.id]);
    while (root.parentId && byId.has(root.parentId) && !seen.has(root.parentId)) {
      seen.add(root.id);
      root = byId.get(root.parentId)!;
    }
    root.replies!.push(item);
  }
  return roots;
}

export function useCommentThread(postId: string) {
  const [comments, setComments] = useState<CommentItem[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(Boolean(postId));
  const [error, setError] = useState<string | null>(null);

  const [activeReply, setActiveReply] = useState<{
    parentCommentId: string;
    reference: CommentReplyReference;
  } | null>(null);

  // Reset when switching posts (adjust-state-on-prop-change); the effect below refetches.
  const [threadPostId, setThreadPostId] = useState(postId);
  if (threadPostId !== postId) {
    setThreadPostId(postId);
    setComments([]);
    setNextCursor(null);
    setIsLoading(Boolean(postId));
    setError(null);
  }

  useEffect(() => {
    if (!postId) return;
    let cancelled = false;

    fetchPostComments(postId, null, 20)
      .then((page) => {
        if (cancelled) return;
        setComments(groupCommentsIntoThreads(page.items.map((c) => mapApiComment(postId, c))));
        setNextCursor(page.next_cursor);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Failed to load comments");
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [postId]);

  const loadMore = useCallback(async () => {
    if (!nextCursor || isLoading) return;
    setIsLoading(true);
    try {
      const page = await fetchPostComments(postId, nextCursor, 20);
      setComments((prev) => [...prev, ...page.items.map((c) => mapApiComment(postId, c))]);
      setNextCursor(page.next_cursor);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load more comments");
    } finally {
      setIsLoading(false);
    }
  }, [postId, nextCursor, isLoading]);

  const clearActiveReply = useCallback(() => {
    setActiveReply(null);
  }, []);

  const setReplyTarget = useCallback((parentCommentId: string, reference: CommentReplyReference) => {
    setActiveReply({ parentCommentId, reference });
  }, []);

  const handleVote = useCallback(async (commentId: string, _direction: "up" | "down") => {
    const updateNode = (
      list: CommentItem[],
      updater: (item: CommentItem) => CommentItem,
    ): CommentItem[] =>
      list.map((item) => ({
        ...(item.id === commentId ? updater(item) : item),
        replies: item.replies ? updateNode(item.replies, updater) : [],
      }));

    setComments((prev) =>
      updateNode(prev, (item) => {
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
        updateNode(prev, (item) => ({
          ...item,
          userVote: res.sharded ? "up" : null,
          shardsCount: res.likes_count,
        })),
      );
    } catch {
      setComments((prev) =>
        updateNode(prev, (item) => {
          const revertUp = item.userVote !== "up";
          return {
            ...item,
            userVote: revertUp ? "up" : null,
            shardsCount: revertUp ? item.shardsCount + 1 : Math.max(0, item.shardsCount - 1),
          };
        }),
      );
    }
  }, []);

  const addComment = useCallback(
    async (payload: CreateCommentPayload) => {
      const replyToId = payload.replyTo?.id ? Number(payload.replyTo.id) : null;
      const created = await createPostComment(postId, payload.content, replyToId);
      const mapped = mapApiComment(postId, created);
      setComments((prev) => {
        if (!mapped.parentId) return [...prev, mapped];
        const flat: CommentItem[] = [];
        for (const root of prev) {
          flat.push({ ...root, replies: [] });
          if (root.replies) flat.push(...root.replies);
        }
        flat.push(mapped);
        return groupCommentsIntoThreads(flat);
      });
      setActiveReply(null);
    },
    [postId],
  );

  const editComment = useCallback(
    async (commentId: string, newContent: string) => {
      const updated = await updatePostComment(Number(commentId), newContent);
      const mapped = mapApiComment(postId, updated);
      setComments((prev) => prev.map((item) => (item.id === commentId ? mapped : item)));
    },
    [postId],
  );

  const deleteComment = useCallback(async (commentId: string) => {
    await deletePostComment(Number(commentId));
    const markDeleted = (list: CommentItem[]): CommentItem[] =>
      list.map((item) => ({
        ...(item.id === commentId ? { ...item, content: "[Comment deleted]" } : item),
        replies: item.replies ? markDeleted(item.replies) : [],
      }));
    setComments((prev) => markDeleted(prev));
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
    activeReply,
    setReplyTarget,
    clearActiveReply,
    handleVote,
    addComment,
    editComment,
    deleteComment,
    togglePinComment,
    isLoading,
    hasMore: nextCursor !== null,
    loadMore,
    error,
  };
}
