"use client";

import { useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { fetchCurrentUser } from "../api/auth-api";
import { currentUserKey } from "./use-current-user";

/**
 * Asks the server whether this person is still the one signed in, and updates the page when not.
 * Rejects when it can't be found out, which changes nothing.
 */
export function useSessionCheck() {
  const queryClient = useQueryClient();
  return useCallback(
    async (username: string): Promise<boolean> => {
      const user = await fetchCurrentUser();
      queryClient.setQueryData(currentUserKey, user);
      return user?.username === username;
    },
    [queryClient],
  );
}
