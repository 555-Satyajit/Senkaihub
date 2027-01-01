import { API_BASE_URL as API_BASE, csrfHeaders } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

type PostCreateSchema = components["schemas"]["PostCreateIn"];
type PostSchema = components["schemas"]["PostOut"];

export type ApiPostCategory = components["schemas"]["PostCategoryOut"];

export interface CreatePostPayload {
  title: string;
  caption: string;
  category_slug: string;
  /** The author's own clan; leave it out for the public feed. */
  clan_slug?: PostCreateSchema["clan_slug"];
  audience?: PostCreateSchema["audience"];
  /** A spoiler vault, and the episode or chapter after which the post is safe. Sent together. */
  vault_id?: PostCreateSchema["vault_id"];
  unlock_unit?: PostCreateSchema["unlock_unit"];
  /** A ready upload from POST /api/media/post-uploads. It works for one post only. */
  image_upload_id?: PostCreateSchema["image_upload_id"];
  is_spoiler: boolean;
  include_in_gallery?: PostCreateSchema["include_in_gallery"];
  /** Defaults to "original" on the server. */
  provenance?: PostCreateSchema["provenance"];
  /** Required when provenance is "repost": a public http(s) link to the original. */
  source_url?: PostCreateSchema["source_url"];
  spoiler_threshold: string;
  poll_options?: string[];
  poll_duration?: string;
}

export interface CreatePostResponse {
  public_id: string;
  title: string;
  caption: string;
  category: ApiPostCategory;
  clan: PostSchema["clan"];
  audience: NonNullable<PostSchema["audience"]>;
  vault_id?: PostSchema["vault_id"];
  unlock_unit?: PostSchema["unlock_unit"];
  image_url: string;
  is_spoiler: boolean;
  include_in_gallery: PostSchema["include_in_gallery"];
  provenance: NonNullable<PostSchema["provenance"]>;
  source_url: NonNullable<PostSchema["source_url"]>;
  spoiler_threshold: string;
  poll_duration: string;
  poll_options: { id: number; text: string; order: number }[];
  created_at: string;
}

export async function fetchPostCategories(): Promise<ApiPostCategory[]> {
  const res = await fetch(`${API_BASE}/api/posts/categories`, {
    credentials: "include",
  });
  if (!res.ok) {
    throw new Error("Failed to load post categories");
  }
  return res.json();
}

export async function createPost(
  payload: CreatePostPayload,
  idempotencyKey?: string
): Promise<CreatePostResponse> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(await csrfHeaders()),
  };
  if (idempotencyKey) {
    headers["Idempotency-Key"] = idempotencyKey;
  }
  const res = await fetch(`${API_BASE}/api/posts/`, {
    method: "POST",
    credentials: "include",
    headers,
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new ApiRequestError(res.status, await res.json().catch(() => null));
  }
  return res.json();
}
