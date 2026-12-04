"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useCurrentUser } from "../hooks/use-current-user";
import { onboardingPath, shouldRedirectToOnboarding } from "../model/auth-redirect";

/** Sends signed-in users who haven't finished onboarding back to it from any other page. */
export function OnboardingGuard() {
  const router = useRouter();
  const pathname = usePathname();
  const { user } = useCurrentUser();

  useEffect(() => {
    if (shouldRedirectToOnboarding(user, pathname)) router.replace(onboardingPath(pathname));
  }, [user, pathname, router]);

  return null;
}
