import type { components } from "@/lib/api/schema";

export type AppNotification = components["schemas"]["NotificationOut"];
export type NotificationKind = AppNotification["kind"];

export const NOTIFICATION_FILTERS = ["all", "unread", "clans"] as const;
export type NotificationFilter = (typeof NOTIFICATION_FILTERS)[number];
