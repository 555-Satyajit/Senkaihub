import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";
import type { PushKeys } from "@/lib/push/this-browser";

export type PushConfig = components["schemas"]["PushConfigOut"];

export async function fetchPushConfig(): Promise<PushConfig> {
  const { data, error, response } = await apiClient.GET("/api/notifications/push");
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function savePushDevice(device: PushKeys): Promise<void> {
  const { error, response } = await apiClient.POST("/api/notifications/push/devices", {
    body: device,
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function removePushDevice(endpoint: string): Promise<void> {
  const { error, response } = await apiClient.POST("/api/notifications/push/devices/remove", {
    body: { endpoint },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
