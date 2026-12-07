import { API_BASE_URL, getCsrfToken } from "@/lib/api/client";

export interface ApiProfile {
  username: string;
  display_name: string;
  bio: string;
  avatar_url: string;
  banner_url: string;
  is_private: boolean;
  shards_earned: number;
  followers_count: number;
  following_count: number;
  is_following: boolean;
  date_joined: string;
}

export interface ProfileUpdatePayload {
  display_name?: string;
  bio?: string;
  avatar_url?: string;
  banner_url?: string;
  is_private?: boolean;
}

export async function fetchProfile(username: string): Promise<ApiProfile> {
  const res = await fetch(`${API_BASE_URL}/api/users/${encodeURIComponent(username)}/profile`, {
    credentials: "include",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw Object.assign(new Error(err.message ?? "Failed to load profile"), { status: res.status });
  }
  return res.json();
}

export async function followUser(username: string): Promise<void> {
  const csrfToken = await getCsrfToken();
  const res = await fetch(`${API_BASE_URL}/api/users/${encodeURIComponent(username)}/follow`, {
    method: "POST",
    credentials: "include",
    headers: csrfToken ? { "X-CSRFToken": csrfToken } : {},
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw Object.assign(new Error(err.message ?? "Failed to follow user"), { status: res.status });
  }
}

export async function unfollowUser(username: string): Promise<void> {
  const csrfToken = await getCsrfToken();
  const res = await fetch(`${API_BASE_URL}/api/users/${encodeURIComponent(username)}/follow`, {
    method: "DELETE",
    credentials: "include",
    headers: csrfToken ? { "X-CSRFToken": csrfToken } : {},
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw Object.assign(new Error(err.message ?? "Failed to unfollow user"), { status: res.status });
  }
}

export async function updateMyProfile(payload: ProfileUpdatePayload): Promise<ApiProfile> {
  const csrfToken = await getCsrfToken();
  const res = await fetch(`${API_BASE_URL}/api/users/me/profile`, {
    method: "PATCH",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}),
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw Object.assign(new Error(err.message ?? "Failed to update profile"), { status: res.status });
  }
  return res.json();
}
