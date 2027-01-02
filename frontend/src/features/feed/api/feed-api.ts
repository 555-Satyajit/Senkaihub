import { PostItem, PostCategory, PostProvenance } from "../model/feed-types";

import { mapApiApexChampion } from "@/features/hall-of-fame";
import { API_BASE_URL as API_BASE, apiClient, csrfHeaders } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

type FeedPostSchema = components["schemas"]["FeedPostOut"];

export interface ApiFeedPost {
  public_id: string;
  author: {
    username: string;
    display_name: string;
    avatar_url: string;
  };
  title: string;
  caption: string;
  category: { id: number; name: string; slug: string; is_gallery_eligible?: boolean };
  clan?: FeedPostSchema["clan"];
  audience?: FeedPostSchema["audience"];
  unlock_unit?: FeedPostSchema["unlock_unit"];
  image_url: string;
  thumbnail_url?: string;
  blur_data_url?: string;
  is_spoiler: boolean;
  include_in_gallery?: boolean;
  is_apex_gallery: FeedPostSchema["is_apex_gallery"];
  is_boosted: FeedPostSchema["is_boosted"];
  apex_champion?: FeedPostSchema["apex_champion"];
  provenance: PostProvenance;
  source_url: NonNullable<FeedPostSchema["source_url"]>;
  is_verified_oc: FeedPostSchema["is_verified_oc"];
  spoiler_threshold: string;
  poll_duration: string;
  poll_options: { id: number; text: string; votes_count: number; order: number }[];
  likes_count: number;
  comments_count: number;
  views_count?: number;
  is_sharded: boolean;
  is_bookmarked: boolean;
  user_vote_option_id?: FeedPostSchema["user_vote_option_id"];
  created_at: string;
}

export interface ApiComment {
  id: number;
  author: {
    username: string;
    display_name: string;
    avatar_url: string;
  };
  content: string;
  created_at: string;
}

export interface ApiPostDetail extends ApiFeedPost {
  comments: ApiComment[];
}

export function mapApiPostToPostItem(p: ApiFeedPost): PostItem {
  const totalVotes = p.poll_options.reduce((sum, o) => sum + o.votes_count, 0);
  return {
    id: p.public_id,
    author: {
      name: p.author.display_name || p.author.username,
      username: p.author.username,
      avatar: p.author.avatar_url || "",
    },
    clan: p.clan ?? null,
    isMembersOnly: p.audience === "clan",
    isSealed: p.audience === "sealed",
    unlockUnit: p.unlock_unit ?? null,
    title: p.title,
    animeTitle: p.category.name,
    spoilerSafeFor: p.is_spoiler ? p.spoiler_threshold || "Spoiler" : undefined,
    category: p.category.name as PostCategory,
    caption: p.caption,
    hashtags: [],
    imageUrl: p.image_url ? p.image_url.replace(/\\/g, "") : "",
    thumbnailUrl: p.thumbnail_url ? p.thumbnail_url.replace(/\\/g, "") : "",
    blurDataUrl: p.blur_data_url || "",
    poll:
      p.poll_options.length >= 2
        ? {
            options: p.poll_options.map((o) => ({
              id: String(o.id),
              text: o.text,
              votes: o.votes_count,
            })),
            duration: p.poll_duration || "1 day",
            totalVotes,
          }
        : undefined,
    likesCount: p.likes_count,
    isSharded: p.is_sharded,
    isBookmarked: p.is_bookmarked,
    isApexGallery: p.is_apex_gallery ?? false,
    isBoosted: p.is_boosted ?? false,
    apexChampion: mapApiApexChampion(p.apex_champion),
    provenance: p.provenance,
    sourceUrl: p.source_url,
    isVerifiedOc: p.is_verified_oc,
    userVoteOptionId: p.user_vote_option_id,
    commentsCount: p.comments_count,
    clanPointsEarned: 0,
    timeAgo: new Date(p.created_at).toLocaleDateString(),
    viewsCount: String(p.views_count ?? 0),
  };
}

/** The home feed or, with `clanSlug`, what the viewer may see of that clan's posts. */
export async function fetchFeedPosts({
  cursor,
  authorUsername,
  clanSlug,
}: {
  cursor?: string | null;
  authorUsername?: string | null;
  clanSlug?: string | null;
} = {}): Promise<{
  items: PostItem[];
  nextCursor: string | null;
}> {
  const url = new URL(`${API_BASE}/api/posts/`);
  url.searchParams.set("limit", "10");
  if (cursor) url.searchParams.set("cursor", cursor);
  if (authorUsername) url.searchParams.set("author_username", authorUsername);
  if (clanSlug) url.searchParams.set("clan", clanSlug);

  const res = await fetch(url.toString(), { credentials: "include" });
  if (!res.ok) throw new Error("Failed to load feed");
  const data: { items: ApiFeedPost[]; next_cursor: string | null } = await res.json();
  return {
    items: data.items.map(mapApiPostToPostItem),
    nextCursor: data.next_cursor,
  };
}

/** The signed-in user's saved posts, the latest saved first. */
export async function fetchSavedPosts(
  cursor: string | null,
): Promise<{ items: PostItem[]; nextCursor: string | null }> {
  const { data, error, response } = await apiClient.GET("/api/posts/saved", {
    params: { query: cursor ? { cursor } : {} },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return { items: data.items.map(mapApiPostToPostItem), nextCursor: data.next_cursor ?? null };
}

export async function fetchPostDetail(publicId: string): Promise<ApiPostDetail> {
  const res = await fetch(`${API_BASE}/api/posts/${publicId}`, { credentials: "include" });
  if (!res.ok) throw new Error("Post not found");
  return res.json();
}

export async function togglePostShard(publicId: string): Promise<{ sharded: boolean; likes_count: number }> {
  const res = await fetch(`${API_BASE}/api/posts/${publicId}/shard`, {
    method: "POST",
    credentials: "include",
    headers: await csrfHeaders(),
  });
  if (!res.ok) throw new Error("Failed to toggle shard");
  return res.json();
}

async function readFeedError(res: Response, fallback: string): Promise<Error> {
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
  return new Error(fallback);
}

export async function votePostPoll(
  publicId: string,
  optionId: number
): Promise<{ option_id: number; total_votes: number; options: { id: number; text: string; votes_count: number }[] }> {
  const res = await fetch(`${API_BASE}/api/posts/${publicId}/vote`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(await csrfHeaders()),
    },
    body: JSON.stringify({ option_id: optionId }),
  });
  if (!res.ok) throw await readFeedError(res, "Failed to vote");
  return res.json();
}

export async function togglePostBookmark(publicId: string): Promise<{ bookmarked: boolean }> {
  const res = await fetch(`${API_BASE}/api/posts/${publicId}/bookmark`, {
    method: "POST",
    credentials: "include",
    headers: await csrfHeaders(),
  });
  if (!res.ok) throw new Error("Failed to update bookmark");
  return res.json();
}

/** Fire-and-forget: a failed view ping must never surface to the user. */
export async function recordPostView(postId: string): Promise<void> {
  try {
    await fetch(`${API_BASE}/api/posts/${postId}/view`, {
      method: "POST",
      credentials: "include",
      headers: await csrfHeaders(),
    });
  } catch {
    // ignore
  }
}

export async function updatePost(
  postId: string,
  data: { title?: string; caption?: string; is_spoiler?: boolean },
): Promise<ApiFeedPost> {
  const res = await fetch(`${API_BASE}/api/posts/${postId}`, {
    method: "PATCH",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(await csrfHeaders()),
    },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to update post (${res.status})`);
  }
  return res.json();
}

export async function deletePost(postId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/posts/${postId}`, {
    method: "DELETE",
    credentials: "include",
    headers: await csrfHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to delete post (${res.status})`);
  }
}
