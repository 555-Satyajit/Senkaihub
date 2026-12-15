import { API_BASE_URL as API_BASE, csrfHeaders } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type PostCreateSchema = components["schemas"]["PostCreateIn"];
type PostSchema = components["schemas"]["PostOut"];

export type ApiPostCategory = components["schemas"]["PostCategoryOut"];

export interface CreatePostPayload {
  title: string;
  caption: string;
  category_slug: string;
  clan_name?: string | null;
  image_url?: string | null;
  thumbnail_url?: string | null;
  blur_data_url?: string;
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
  clan_name: string;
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

export interface UploadedPostImage {
  url: string;
  thumbnail_url: string;
  blur_data_url: string;
}

export async function uploadPostImage(file: File): Promise<UploadedPostImage> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE}/api/media/post-image`, {
    method: "POST",
    credentials: "include",
    headers: await csrfHeaders(),
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to upload image");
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
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to create post");
  }
  return res.json();
}
