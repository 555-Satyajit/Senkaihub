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
    if (!shouldRedirectToOnboarding(user, pathname)) return;
    // With the query: a popup's link says there which notification it opened.
    router.replace(onboardingPath(pathname + window.location.search));
  }, [user, pathname, router]);

  return null;
}
