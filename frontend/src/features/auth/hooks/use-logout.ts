"use client";

import { useMutation } from "@tanstack/react-query";
import { logout } from "../api/auth-api";
import { useForgetUser } from "./use-forget-user";

export function useLogout() {
  const forgetUser = useForgetUser();
  return useMutation({ mutationFn: logout, onSuccess: forgetUser });
}
