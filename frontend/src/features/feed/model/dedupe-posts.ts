import type { PostItem } from "./feed-types";

/**
 * Deduplicate feed posts by `id`, preserving the first occurrence.
 * Needed because a boosted Apex Gallery post on page 1 may appear again organically on a later page.
 */
export function dedupePosts(posts: readonly PostItem[]): PostItem[] {
  const seen = new Set<string>();
  const result: PostItem[] = [];
  for (const post of posts) {
    if (seen.has(post.id)) continue;
    seen.add(post.id);
    result.push(post);
  }
  return result;
}
