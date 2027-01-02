"use client";

import { useMemo } from "react";
import { useInfiniteQuery, useQueryClient, type InfiniteData } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { fetchSavedPosts } from "../api/feed-api";
import { dedupePosts } from "../model/dedupe-posts";
import type { PostItem } from "../model/feed-types";

type Page = Awaited<ReturnType<typeof fetchSavedPosts>>;

/** The signed-in user's saved posts. */
export function useSavedPosts() {
  const { user } = useCurrentUser();
  const queryClient = useQueryClient();
  const queryKey = ["posts", "saved", user?.username ?? ""];
  const query = useInfiniteQuery({
    queryKey,
    queryFn: ({ pageParam }) => fetchSavedPosts(pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.nextCursor,
    enabled: user !== null,
    staleTime: 0, // posts are saved on other pages
  });
  const pages = query.data?.pages;
  const posts = useMemo(() => dedupePosts(pages?.flatMap((page) => page.items) ?? []), [pages]);

  const change = (items: (items: PostItem[]) => PostItem[]) =>
    queryClient.setQueryData<InfiniteData<Page>>(
      queryKey,
      (data) =>
        data && {
          ...data,
          pages: data.pages.map((page) => ({ ...page, items: items(page.items) })),
        },
    );
  return {
    ...query,
    posts,
    update: (post: PostItem) =>
      change((items) => items.map((item) => (item.id === post.id ? post : item))),
    remove: (postId: string) => change((items) => items.filter((item) => item.id !== postId)),
  };
}
