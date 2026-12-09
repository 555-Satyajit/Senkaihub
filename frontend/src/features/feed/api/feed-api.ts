import { PostItem, PostCategory } from "../model/feed-types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function getCookie(name: string): string {
  if (typeof document === "undefined") return "";
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : "";
}

export interface ApiFeedPost {
  public_id: string;
  author: {
    username: string;
    display_name: string;
    avatar_url: string;
  };
  title: string;
  caption: string;
  category: { id: number; name: string; slug: string };
  clan_name: string;
  image_url: string;
  thumbnail_url?: string;
  blur_data_url?: string;
  is_spoiler: boolean;
  spoiler_threshold: string;
  poll_duration: string;
  poll_options: { id: number; text: string; votes_count: number; order: number }[];
  likes_count: number;
  comments_count: number;
  views_count?: number;
  is_sharded: boolean;
  is_bookmarked: boolean;
  user_vote_option_id: number | null;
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
      clan: p.clan_name || "Public Feed",
      clanBadgeColor: "hsl(var(--primary))",
      verified: true,
    },
    title: p.title,
    animeTitle: p.category.name,
    spoilerSafeFor: p.is_spoiler ? p.spoiler_threshold : undefined,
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
    userVoteOptionId: p.user_vote_option_id,
    commentsCount: p.comments_count,
    clanPointsEarned: 0,
    timeAgo: new Date(p.created_at).toLocaleDateString(),
    viewsCount: String(p.views_count ?? 0),
    topLikedBy: { username: p.author.username, avatar: p.author.avatar_url || "" },
    otherLikesCount: Math.max(0, p.likes_count - 1),
  };
}

export async function fetchFeedPosts(
  cursor?: string | null,
  authorUsername?: string | null
): Promise<{
  items: PostItem[];
  nextCursor: string | null;
}> {
  const url = new URL(`${API_BASE}/api/posts/`);
  url.searchParams.set("limit", "10");
  if (cursor) url.searchParams.set("cursor", cursor);
  if (authorUsername) url.searchParams.set("author_username", authorUsername);

  const res = await fetch(url.toString(), { credentials: "include" });
  if (!res.ok) throw new Error("Failed to load feed");
  const data: { items: ApiFeedPost[]; next_cursor: string | null } = await res.json();
  return {
    items: data.items.map(mapApiPostToPostItem),
    nextCursor: data.next_cursor,
  };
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
    headers: { "X-CSRFToken": getCookie("csrftoken") },
  });
  if (!res.ok) throw new Error("Failed to toggle shard");
  return res.json();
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
      "X-CSRFToken": getCookie("csrftoken"),
    },
    body: JSON.stringify({ option_id: optionId }),
  });
  if (!res.ok) throw new Error("Failed to vote");
  return res.json();
}

export async function addPostComment(publicId: string, content: string): Promise<ApiComment> {
  const res = await fetch(`${API_BASE}/api/posts/${publicId}/comments`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": getCookie("csrftoken"),
    },
    body: JSON.stringify({ content }),
  });
  if (!res.ok) throw new Error("Failed to add comment");
  return res.json();
}

export async function recordPostView(postId: string): Promise<void> {
  await fetch(`${API_BASE}/api/posts/${postId}/view`, {
    method: "POST",
    credentials: "include",
    headers: {
      "X-CSRFToken": getCookie("csrftoken"),
    },
  }).catch(() => {});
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
      "X-CSRFToken": getCookie("csrftoken"),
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
    headers: {
      "X-CSRFToken": getCookie("csrftoken"),
    },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to delete post (${res.status})`);
  }
}
