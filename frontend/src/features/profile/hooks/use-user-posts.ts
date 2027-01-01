import { useQuery } from "@tanstack/react-query";
import { fetchFeedPosts } from "@/features/feed/api/feed-api";

export const userPostsKey = (username: string) => ["posts", "by-author", username.toLowerCase()] as const;

/**
 * First page of a user's posts. Keyed per username, so switching profiles never shows the
 * previous user's posts while the next ones load.
 */
export function useUserPosts(username: string | undefined) {
  return useQuery({
    queryKey: userPostsKey(username ?? ""),
    queryFn: () => fetchFeedPosts({ authorUsername: username! }),
    enabled: Boolean(username),
    staleTime: 30_000,
  });
}
