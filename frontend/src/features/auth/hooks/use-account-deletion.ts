"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { keepAccount, requestAccountDeletion } from "../api/auth-api";
import { currentUserKey } from "./use-current-user";
import { useForgetUser } from "./use-forget-user";

/** Takes the typed username. Afterwards the person is signed out, as after logging out. */
export function useDeleteAccount() {
  const forgetUser = useForgetUser();
  return useMutation({ mutationFn: requestAccountDeletion, onSuccess: forgetUser });
}

export function useKeepAccount() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: keepAccount,
    onSuccess: (user) => {
      // Until now the server answered as if they were signed out.
      void queryClient.invalidateQueries({ refetchType: "none" });
      queryClient.setQueryData(currentUserKey, user);
    },
  });
}
