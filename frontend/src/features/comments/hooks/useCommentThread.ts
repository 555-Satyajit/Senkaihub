"use client";

import { useState, useCallback, useSyncExternalStore } from "react";
import { CommentItem, CommentReplyReference, CreateCommentPayload } from "../model/comment-types";
import { sampleUserProfile } from "@/features/profile/model/profile-types";
import { 
  getCommentsSnapshot, 
  getCommentsServerSnapshot, 
  addCommentToStore, 
  subscribeComments 
} from "../model/comment-store";

export function useCommentThread(postId: string) {
  const storeComments = useSyncExternalStore(
    subscribeComments,
    () => getCommentsSnapshot(postId),
    getCommentsServerSnapshot
  );

  const [localOverrides, setLocalOverrides] = useState<CommentItem[] | null>(null);

  const comments = localOverrides ?? storeComments;

  // Active reply target
  const [activeReply, setActiveReply] = useState<{
    parentCommentId: string;
    reference: CommentReplyReference;
  } | null>(null);

  const clearActiveReply = useCallback(() => {
    setActiveReply(null);
  }, []);

  const setReplyTarget = useCallback((parentCommentId: string, reference: CommentReplyReference) => {
    setActiveReply({ parentCommentId, reference });
  }, []);

  // Upvote / Downvote (Soul Shards)
  const handleVote = useCallback((commentId: string, direction: "up" | "down") => {
    const updateInTree = (list: CommentItem[]): CommentItem[] => {
      return list.map((item) => {
        if (item.id === commentId) {
          const currentVote = item.userVote;
          let newVote: "up" | "down" | null = direction;
          let diff = 0;

          if (currentVote === direction) {
            newVote = null;
            diff = direction === "up" ? -1 : 1;
          } else if (currentVote === null) {
            diff = direction === "up" ? 1 : -1;
          } else {
            diff = direction === "up" ? 2 : -2;
          }

          return {
            ...item,
            userVote: newVote,
            shardsCount: item.shardsCount + diff,
          };
        }

        if (item.replies && item.replies.length > 0) {
          return {
            ...item,
            replies: updateInTree(item.replies),
          };
        }

        return item;
      });
    };

    setLocalOverrides((prev) => updateInTree(prev ?? storeComments));
  }, [storeComments]);

  // Add Comment / Reply
  const addComment = useCallback((payload: CreateCommentPayload) => {
    const authorUsername = sampleUserProfile?.handle?.replace(/^@/, "") || "altersky";
    const authorName = sampleUserProfile?.name || "Altersky";
    const authorAvatar = sampleUserProfile?.avatar || "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=80&auto=format&fit=crop&q=80";
    const authorClan = sampleUserProfile?.clanName || "Shadow Monarchs";

    const newComment: CommentItem = {
      id: `comm-${Date.now()}`,
      postId: payload.postId,
      author: {
        name: authorName,
        username: authorUsername,
        avatar: authorAvatar,
        clan: authorClan,
        clanBadgeColor: "hsl(var(--primary))",
      },
      content: payload.content,
      createdAt: new Date().toISOString(),
      timeAgo: "Just now",
      shardsCount: 1,
      userVote: "up",
      parentId: payload.parentId || null,
      replyTo: payload.replyTo || undefined,
      isSpoiler: payload.isSpoiler || false,
      replies: [],
    };

    if (!payload.parentId) {
      addCommentToStore(payload.postId, payload);
    } else {
      const insertReply = (list: CommentItem[]): CommentItem[] => {
        return list.map((item) => {
          if (item.id === payload.parentId) {
            return {
              ...item,
              replies: [...(item.replies || []), newComment],
            };
          }
          if (item.replies && item.replies.length > 0) {
            return {
              ...item,
              replies: insertReply(item.replies),
            };
          }
          return item;
        });
      };

      setLocalOverrides((prev) => insertReply(prev ?? storeComments));
    }

    setActiveReply(null);
  }, [storeComments]);

  // Edit Comment (for comment author)
  const editComment = useCallback((commentId: string, newContent: string) => {
    const updateContent = (list: CommentItem[]): CommentItem[] => {
      return list.map((item) => {
        if (item.id === commentId) {
          return { ...item, content: newContent };
        }
        if (item.replies && item.replies.length > 0) {
          return { ...item, replies: updateContent(item.replies) };
        }
        return item;
      });
    };

    setLocalOverrides((prev) => updateContent(prev ?? storeComments));
  }, [storeComments]);

  // Delete / Remove Comment (for comment author OR post owner)
  const deleteComment = useCallback((commentId: string) => {
    const removeFromTree = (list: CommentItem[]): CommentItem[] => {
      return list
        .filter((item) => item.id !== commentId)
        .map((item) => {
          if (item.replies && item.replies.length > 0) {
            return { ...item, replies: removeFromTree(item.replies) };
          }
          return item;
        });
    };

    setLocalOverrides((prev) => removeFromTree(prev ?? storeComments));
  }, [storeComments]);

  // Toggle Pin Comment (for post owner)
  const togglePinComment = useCallback((commentId: string) => {
    const updatePin = (list: CommentItem[]): CommentItem[] => {
      return list.map((item) => {
        if (item.id === commentId) {
          return { ...item, isPinned: !item.isPinned };
        }
        // Unpin others if pinning this one at top level
        if (item.replies && item.replies.length > 0) {
          return { ...item, replies: updatePin(item.replies) };
        }
        return item;
      });
    };

    setLocalOverrides((prev) => updatePin(prev ?? storeComments));
  }, [storeComments]);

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
  };
}
