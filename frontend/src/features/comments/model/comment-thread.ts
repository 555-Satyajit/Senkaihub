import type { ApiThreadComment } from "../api/comment-api";
import { CommentItem } from "./comment-types";

export const DELETED_COMMENT_TEXT = "[Comment deleted]";
/** The server rejects edits after this window; the UI hides "Edit" to match. */
export const COMMENT_EDIT_WINDOW_MS = 15 * 60 * 1000;

export function formatTimeAgo(iso: string, now: number = Date.now()): string {
  const diffSec = Math.max(0, Math.floor((now - new Date(iso).getTime()) / 1000));
  if (diffSec < 60) return "Just now";
  const mins = Math.floor(diffSec / 60);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

export function mapApiComment(postId: string, c: ApiThreadComment): CommentItem {
  return {
    id: String(c.id),
    postId,
    author: {
      name: c.author.display_name || c.author.username,
      username: c.author.username,
      avatar: c.author.avatar_url || "",
      clan: "",
    },
    content: c.is_deleted ? DELETED_COMMENT_TEXT : c.content,
    createdAt: c.created_at,
    timeAgo: formatTimeAgo(c.created_at),
    shardsCount: c.like_count,
    userVote: c.is_sharded ? "up" : null,
    replyTo: c.reply_to
      ? {
          id: String(c.reply_to.id),
          authorUsername: c.reply_to.author_username,
          snippet: c.reply_to.is_deleted ? DELETED_COMMENT_TEXT : c.reply_to.content,
        }
      : undefined,
    parentId: c.reply_to ? String(c.reply_to.id) : null,
    replies: [],
  };
}

/** Flattens a two-level thread back to a list (roots first, then their replies). */
export function flattenThreads(roots: CommentItem[]): CommentItem[] {
  const flat: CommentItem[] = [];
  for (const root of roots) {
    flat.push({ ...root, replies: [] });
    if (root.replies) flat.push(...root.replies);
  }
  return flat;
}

/**
 * Groups a flat comment list into root comments with all descendants attached to their
 * root (YouTube-style single level of replies). Orphans whose parent is not loaded are roots.
 */
export function groupCommentsIntoThreads(flat: CommentItem[]): CommentItem[] {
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

/** Adds comments (a new page or a newly created comment) and re-threads, skipping duplicates. */
export function mergeComments(roots: CommentItem[], incoming: CommentItem[]): CommentItem[] {
  const flat = flattenThreads(roots);
  const known = new Set(flat.map((c) => c.id));
  for (const c of incoming) {
    if (!known.has(c.id)) {
      flat.push(c);
      known.add(c.id);
    }
  }
  return groupCommentsIntoThreads(flat);
}

/** Applies `updater` to the comment with `commentId` at any depth, keeping its replies. */
export function updateCommentInTree(
  list: CommentItem[],
  commentId: string,
  updater: (item: CommentItem) => CommentItem,
): CommentItem[] {
  return list.map((item) => {
    const replies = item.replies ? updateCommentInTree(item.replies, commentId, updater) : [];
    if (item.id !== commentId) return { ...item, replies };
    return { ...updater(item), replies };
  });
}

export function countComments(roots: CommentItem[]): number {
  return roots.reduce((acc, c) => acc + 1 + (c.replies ? c.replies.length : 0), 0);
}

export function isWithinEditWindow(createdAt: string, now: number): boolean {
  return now - new Date(createdAt).getTime() <= COMMENT_EDIT_WINDOW_MS;
}
