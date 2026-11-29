"use client";

import { CommentItem, CreateCommentPayload } from "./comment-types";
import { sampleCommentsByPostId } from "./sample-comments";

const LOCAL_COMMENTS_STORAGE_KEY = "senkaihub_local_comments";

// In-memory cache + subscribers for external sync
let localCommentsCache: Record<string, CommentItem[]> | null = null;
const listeners = new Set<() => void>();

function notify() {
  listeners.forEach((l) => l());
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("senkaihub_comments_updated"));
  }
}

export function subscribeComments(callback: () => void) {
  listeners.add(callback);
  if (typeof window !== "undefined") {
    window.addEventListener("senkaihub_comments_updated", callback);
    window.addEventListener("storage", callback);
  }
  return () => {
    listeners.delete(callback);
    if (typeof window !== "undefined") {
      window.removeEventListener("senkaihub_comments_updated", callback);
      window.removeEventListener("storage", callback);
    }
  };
}

// Stable cache per post
const postCommentsSnapshotCache: Record<string, CommentItem[]> = {};
const SERVER_EMPTY_COMMENTS: CommentItem[] = [];

export function getCommentsSnapshot(postId: string): CommentItem[] {
  if (typeof window === "undefined") return SERVER_EMPTY_COMMENTS;

  if (!localCommentsCache) {
    try {
      const stored = localStorage.getItem(LOCAL_COMMENTS_STORAGE_KEY);
      localCommentsCache = stored ? JSON.parse(stored) : {};
    } catch {
      localCommentsCache = {};
    }
  }

  const baseComments = sampleCommentsByPostId[postId] || [];
  const localComments = localCommentsCache?.[postId] || [];
  const total = [...baseComments, ...localComments];

  // Simple equality check to preserve object identity for useSyncExternalStore
  const prev = postCommentsSnapshotCache[postId];
  if (prev && prev.length === total.length && prev.every((item, i) => item.id === total[i].id)) {
    return prev;
  }

  postCommentsSnapshotCache[postId] = total;
  return total;
}

export function getCommentsServerSnapshot(): CommentItem[] {
  return SERVER_EMPTY_COMMENTS;
}

export function addCommentToStore(postId: string, payload: CreateCommentPayload): CommentItem {
  const newComment: CommentItem = {
    id: `comm-${Date.now()}`,
    postId,
    author: {
      name: "Altersky",
      username: "altersky",
      avatar: "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=80&auto=format&fit=crop&q=80",
      clan: "Shadow Monarchs",
      clanBadgeColor: "#7940CF",
      verified: true,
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

  if (!localCommentsCache) {
    if (typeof window !== "undefined") {
      try {
        const stored = localStorage.getItem(LOCAL_COMMENTS_STORAGE_KEY);
        localCommentsCache = stored ? JSON.parse(stored) : {};
      } catch {
        localCommentsCache = {};
      }
    } else {
      localCommentsCache = {};
    }
  }

  const cache = localCommentsCache || {};
  const postComments = cache[postId] || [];
  cache[postId] = [...postComments, newComment];
  localCommentsCache = cache;

  if (typeof window !== "undefined") {
    try {
      localStorage.setItem(LOCAL_COMMENTS_STORAGE_KEY, JSON.stringify(localCommentsCache));
    } catch {
      // Storage quota or disabled fallback
    }
  }

  notify();
  return newComment;
}
