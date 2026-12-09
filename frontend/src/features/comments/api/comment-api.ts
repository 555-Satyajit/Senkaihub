const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function getCookie(name: string): string {
  if (typeof document === "undefined") return "";
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : "";
}

export interface ApiReplyToPreview {
  id: number;
  author_username: string;
  content: string;
  is_deleted: boolean;
}

export interface ApiThreadComment {
  id: number;
  author: {
    username: string;
    display_name: string;
    avatar_url: string;
  };
  content: string;
  is_deleted: boolean;
  edited_at: string | null;
  reply_count: number;
  like_count: number;
  is_sharded?: boolean;
  reply_to: ApiReplyToPreview | null;
  created_at: string;
}

export interface ApiCommentPage {
  items: ApiThreadComment[];
  next_cursor: string | null;
}

export async function fetchPostComments(
  postId: string,
  cursor?: string | null,
  limit = 20,
): Promise<ApiCommentPage> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (cursor) params.set("cursor", cursor);
  const res = await fetch(`${API_BASE}/api/posts/${postId}/comments?${params}`, {
    credentials: "include",
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch comments (${res.status})`);
  }
  return res.json();
}

export async function createPostComment(
  postId: string,
  content: string,
  replyToId?: number | null,
): Promise<ApiThreadComment> {
  const idempotencyKey =
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`;

  const res = await fetch(`${API_BASE}/api/posts/${postId}/comments`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": getCookie("csrftoken"),
      "Idempotency-Key": idempotencyKey,
    },
    body: JSON.stringify({
      content,
      reply_to_id: replyToId ?? null,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to post comment (${res.status})`);
  }
  return res.json();
}

export async function updatePostComment(
  commentId: number,
  content: string,
): Promise<ApiThreadComment> {
  const res = await fetch(`${API_BASE}/api/posts/comments/${commentId}`, {
    method: "PATCH",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": getCookie("csrftoken"),
    },
    body: JSON.stringify({ content }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to update comment (${res.status})`);
  }
  return res.json();
}

export async function deletePostComment(commentId: number): Promise<void> {
  const res = await fetch(`${API_BASE}/api/posts/comments/${commentId}`, {
    method: "DELETE",
    credentials: "include",
    headers: {
      "X-CSRFToken": getCookie("csrftoken"),
    },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to delete comment (${res.status})`);
  }
}

export async function toggleCommentShard(
  commentId: number,
): Promise<{ sharded: boolean; likes_count: number }> {
  const res = await fetch(`${API_BASE}/api/posts/comments/${commentId}/shard`, {
    method: "POST",
    credentials: "include",
    headers: {
      "X-CSRFToken": getCookie("csrftoken"),
    },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to toggle comment shard (${res.status})`);
  }
  return res.json();
}
