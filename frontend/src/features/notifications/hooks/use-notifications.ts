"use client";

import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { useFeatureFlag } from "@/features/flags/hooks/useFeatureFlags";
import {
  fetchNotifications,
  fetchUnreadCount,
  markNotificationsRead,
} from "../api/notifications-api";
import type { NotificationFilter } from "../model/notification";

const POLL_MS = 60_000;

/** Every account's lists and counts, for changes that decide which notifications one may see. */
export const allNotificationsKey = ["notifications"] as const;

/** Per account, so signing in as somebody else never shows the last person's. */
const notificationKeys = {
  lists: (username: string) => ["notifications", username, "list"] as const,
  list: (username: string, filter: NotificationFilter) =>
    ["notifications", username, "list", filter] as const,
  unread: (username: string) => ["notifications", username, "unread"] as const,
};

/** Whether the feature is on, and who is asking: nothing is fetched for a signed-out visitor. */
function useReader() {
  const isOn = useFeatureFlag("notifications");
  const { user } = useCurrentUser();
  return { isOn, username: user?.username ?? "", isAsked: isOn && Boolean(user) };
}

/** Asks again every minute while the tab is visible. A new count means the lists are outdated. */
export function useUnreadCount() {
  const queryClient = useQueryClient();
  const { isOn, username, isAsked } = useReader();
  const query = useQuery({
    queryKey: notificationKeys.unread(username),
    queryFn: async () => {
      const count = await fetchUnreadCount();
      const last = queryClient.getQueryData<number>(notificationKeys.unread(username));
      if (last !== undefined && last !== count) {
        void queryClient.invalidateQueries({ queryKey: notificationKeys.lists(username) });
      }
      return count;
    },
    enabled: isAsked,
    refetchInterval: POLL_MS,
  });
  return { isOn, count: isAsked ? (query.data ?? 0) : 0 };
}

export function useNotifications(filter: NotificationFilter) {
  const { username, isAsked } = useReader();
  const query = useInfiniteQuery({
    queryKey: notificationKeys.list(username, filter),
    queryFn: ({ pageParam }) => fetchNotifications(filter, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor,
    enabled: isAsked,
    staleTime: 0, // opening the bell always asks for the newest
  });
  return {
    notifications: query.data?.pages.flatMap((page) => page.items) ?? [],
    isLoading: query.isPending,
    /** The first page failed: there is nothing to show. */
    isError: !query.data && query.isError,
    /** A later page failed; the loaded ones stay. */
    isLoadMoreError: query.isFetchNextPageError,
    isLoadingMore: query.isFetchingNextPage,
    hasMore: query.hasNextPage,
    loadMore: () => void query.fetchNextPage(),
    retry: () => void query.refetch(),
  };
}

export function useMarkRead() {
  const queryClient = useQueryClient();
  const { username } = useReader();
  return useMutation({
    mutationFn: markNotificationsRead,
    onSuccess: (count) => queryClient.setQueryData(notificationKeys.unread(username), count),
    onSettled: () => queryClient.invalidateQueries({ queryKey: notificationKeys.lists(username) }),
  });
}
