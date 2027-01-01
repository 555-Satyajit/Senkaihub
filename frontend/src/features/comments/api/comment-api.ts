import { API_BASE_URL as API_BASE, csrfHeaders } from "@/lib/api/client";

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

async function readCommentError(res: Response, fallback: string): Promise<Error> {
  const body: unknown = await res.json().catch(() => null);
  if (body && typeof body === "object") {
    const record = body as { message?: unknown; detail?: unknown };
    if (typeof record.message === "string" && record.message.trim()) {
      return new Error(record.message);
    }
    if (typeof record.detail === "string" && record.detail.trim()) {
      return new Error(record.detail);
    }
  }
  return new Error(`${fallback} (${res.status})`);
}

export async function createPostComment(
  postId: string,
  content: string,
  replyToId: number | null | undefined,
  idempotencyKey: string,
): Promise<ApiThreadComment> {
  const res = await fetch(`${API_BASE}/api/posts/${postId}/comments`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(await csrfHeaders()),
      "Idempotency-Key": idempotencyKey,
    },
    body: JSON.stringify({
      content,
      reply_to_id: replyToId ?? null,
    }),
  });
  if (!res.ok) throw await readCommentError(res, "Failed to post comment");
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
      ...(await csrfHeaders()),
    },
    body: JSON.stringify({ content }),
  });
  if (!res.ok) throw await readCommentError(res, "Failed to update comment");
  return res.json();
}

export async function deletePostComment(commentId: number): Promise<void> {
  const res = await fetch(`${API_BASE}/api/posts/comments/${commentId}`, {
    method: "DELETE",
    credentials: "include",
    headers: await csrfHeaders(),
  });
  if (!res.ok) throw await readCommentError(res, "Failed to delete comment");
}

export async function toggleCommentShard(
  commentId: number,
): Promise<{ sharded: boolean; likes_count: number }> {
  const res = await fetch(`${API_BASE}/api/posts/comments/${commentId}/shard`, {
    method: "POST",
    credentials: "include",
    headers: await csrfHeaders(),
  });
  if (!res.ok) throw await readCommentError(res, "Failed to toggle comment shard");
  return res.json();
}
