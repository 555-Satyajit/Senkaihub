const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function getCookie(name: string): string {
  if (typeof document === "undefined") return "";
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : "";
}

export interface ApiPostCategory {
  id: number;
  name: string;
  slug: string;
}

export interface CreatePostPayload {
  title: string;
  caption: string;
  category_slug: string;
  clan_name?: string | null;
  image_url?: string | null;
  thumbnail_url?: string | null;
  blur_data_url?: string;
  is_spoiler: boolean;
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
    headers: {
      "X-CSRFToken": getCookie("csrftoken"),
    },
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
    "X-CSRFToken": getCookie("csrftoken"),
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
