"use client";

import { useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { unsubscribeThisBrowser } from "@/lib/push/this-browser";
import { currentUserKey } from "./use-current-user";

/** Once the server has ended the session: leaves nothing of the person in this browser. */
export function useForgetUser() {
  const queryClient = useQueryClient();
  return useCallback(() => {
    // Nobody waits for it: the server has already removed this device.
    unsubscribeThisBrowser().catch(() => undefined);
    // Clearing alone tells no component that is already on screen that the person is gone.
    queryClient.setQueryData(currentUserKey, null);
    // Nothing cached for the previous user may leak into the next session.
    queryClient.clear();
  }, [queryClient]);
}
