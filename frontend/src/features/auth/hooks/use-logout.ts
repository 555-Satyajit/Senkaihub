"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { logout } from "../api/auth-api";
import { currentUserKey } from "./use-current-user";

export function useLogout() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: logout,
    onSuccess: () => {
      // Clearing alone tells no component that is already on screen that the person is gone.
      queryClient.setQueryData(currentUserKey, null);
      // Nothing cached for the previous user may leak into the next session.
      queryClient.clear();
    },
  });
}
