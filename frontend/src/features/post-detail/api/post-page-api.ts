import { cache } from "react";
import { cookies } from "next/headers";
import { mapApiPostToPostItem, type ApiFeedPost } from "@/features/feed/api/feed-api";
import type { PostItem } from "@/features/feed/model/feed-types";
import { API_BASE_URL } from "@/lib/api/client";
import { vaultLockOf, type VaultLock } from "../model/locked-post";

export type PostPageResult =
  | { status: "found"; post: PostItem }
  | { status: "locked"; lock: VaultLock }
  | { status: "missing" };

/** The post for its page and its metadata, asked for once per request with the visitor's cookies. */
export const fetchPostForPage = cache(async (id: string): Promise<PostPageResult> => {
  const cookie = (await cookies()).toString();
  const res = await fetch(`${API_BASE_URL}/api/posts/${encodeURIComponent(id)}`, {
    headers: cookie ? { Cookie: cookie } : undefined,
    cache: "no-store",
  });
  if (res.ok) {
    const data: ApiFeedPost = await res.json();
    return { status: "found", post: mapApiPostToPostItem(data) };
  }
  const lock = vaultLockOf(await res.json().catch(() => null));
  return lock ? { status: "locked", lock } : { status: "missing" };
});
