"use client";

import { useRouter } from "next/navigation";
import { AccountActionButton } from "../components/AccountActionButton";
import { useCurrentUser } from "../hooks/use-current-user";
import { useLogout } from "../hooks/use-logout";
import { LOGIN_PATH } from "../model/auth-redirect";

export function AccountActionContainer() {
  const router = useRouter();
  const { user, isLoading } = useCurrentUser();
  const logout = useLogout();

  // Keep the slot's size while the session loads so the sidebar doesn't jump.
  if (isLoading) return <div className="w-11 h-11" aria-hidden="true" />;

  return (
    <AccountActionButton
      isSignedIn={Boolean(user)}
      isLoggingOut={logout.isPending}
      onLogout={() => logout.mutate(undefined, { onSuccess: () => router.replace(LOGIN_PATH) })}
    />
  );
}
