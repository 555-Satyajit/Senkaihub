import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { AppNotification, NotificationFilter } from "../model/notification";

export interface NotificationPage {
  items: AppNotification[];
  next_cursor: string | null;
}

export async function fetchNotifications(
  filter: NotificationFilter,
  cursor: string | null,
): Promise<NotificationPage> {
  const { data, error, response } = await apiClient.GET("/api/notifications/", {
    params: {
      query: {
        cursor: cursor ?? undefined,
        unread: filter === "unread" || undefined,
        clans: filter === "clans" || undefined,
      },
    },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** One of the reader's own; null when it is gone or they may not see it any more. */
export async function fetchNotification(id: number): Promise<AppNotification | null> {
  const { data, error, response } = await apiClient.GET("/api/notifications/{notification_id}", {
    params: { path: { notification_id: id } },
  });
  if (response.status === 404) return null;
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchUnreadCount(): Promise<number> {
  const { data, error, response } = await apiClient.GET("/api/notifications/unread-count");
  if (error) throw new ApiRequestError(response.status, error);
  return data.count;
}

/** Mark these as read, or everything with "all". Returns how many unread ones are left. */
export async function markNotificationsRead(which: number[] | "all"): Promise<number> {
  const { data, error, response } = await apiClient.POST("/api/notifications/read", {
    body: which === "all" ? { all: true } : { ids: which, all: false },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data.count;
}
