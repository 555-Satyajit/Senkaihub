"use client";

import { useState } from "react";
import { redirectToGoogleSignIn } from "../api/auth-api";
import { LOGIN_PATH, safeNextPath } from "../model/auth-redirect";

export function useGoogleSignIn() {
  const [isRedirecting, setIsRedirecting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const start = async (next: string | null) => {
    setIsRedirecting(true);
    setError(null);
    try {
      // Google returns to /login, which routes the user on (onboarding or `next`).
      const callback = new URL(LOGIN_PATH, window.location.origin);
      callback.searchParams.set("next", safeNextPath(next));
      await redirectToGoogleSignIn(callback.toString());
      // The page is navigating away; keep the pending state until it does.
    } catch {
      setIsRedirecting(false);
      setError("We couldn't reach SenkaiHub to start Google sign-in. Please try again.");
    }
  };

  return { start, isRedirecting, error };
}
