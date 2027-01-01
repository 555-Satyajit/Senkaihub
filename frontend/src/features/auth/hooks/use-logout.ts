"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { unsubscribeThisBrowser } from "@/lib/push/this-browser";
import { logout } from "../api/auth-api";
import { currentUserKey } from "./use-current-user";

export function useLogout() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: logout,
    onSuccess: () => {
      // Nobody waits for it: the server has already removed this device.
      unsubscribeThisBrowser().catch(() => undefined);
      // Clearing alone tells no component that is already on screen that the person is gone.
      queryClient.setQueryData(currentUserKey, null);
      // Nothing cached for the previous user may leak into the next session.
      queryClient.clear();
    },
  });
}
