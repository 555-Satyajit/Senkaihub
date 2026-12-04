"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { logout } from "../api/auth-api";

export function useLogout() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: logout,
    // Nothing cached for the previous user may leak into the next session.
    onSuccess: () => queryClient.clear(),
  });
}
