import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { NotificationSettings, SettingsChange } from "../model/notification-settings";

export async function fetchNotificationSettings(): Promise<NotificationSettings> {
  const { data, error, response } = await apiClient.GET("/api/notifications/settings");
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** Changes only what is given. Returns all settings. */
export async function saveNotificationSettings(
  change: SettingsChange,
): Promise<NotificationSettings> {
  const { data, error, response } = await apiClient.PATCH("/api/notifications/settings", {
    body: change,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}
