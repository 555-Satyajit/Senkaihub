"use client";

import { useNotificationEvents } from "../hooks/use-notifications";

/** Keeps the unread count current on every page. Shows nothing itself. */
export function NotificationListener() {
  useNotificationEvents();
  return null;
}
