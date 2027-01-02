import { SUPPORT_EMAIL } from "@/lib/support";

export const DEFAULT_AFTER_SIGN_IN = "/feed";
export const ONBOARDING_PATH = "/onboarding";
export const LOGIN_PATH = "/login";

// Pages a user who still needs onboarding may stay on without being sent to /onboarding.
const ONBOARDING_EXEMPT_PATHS = [
  ONBOARDING_PATH,
  LOGIN_PATH,
  "/terms",
  "/privacy",
  "/guidelines",
  "/support",
];

/** Only same-site relative paths are allowed as a post-login destination (no open redirects). */
export function safeNextPath(next: string | null | undefined, fallback = DEFAULT_AFTER_SIGN_IN) {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) {
    return fallback;
  }
  if (next === LOGIN_PATH || next.startsWith(`${LOGIN_PATH}?`)) return fallback;
  return next;
}

/** The login page, coming back to `next` afterwards. */
export function loginPath(next: string): string {
  return `${LOGIN_PATH}?next=${encodeURIComponent(safeNextPath(next))}`;
}

export function onboardingPath(next: string | null | undefined): string {
  return `${ONBOARDING_PATH}?next=${encodeURIComponent(safeNextPath(next))}`;
}

/** Where a user who just signed in should land. */
export function postSignInPath(
  user: { needs_onboarding: boolean },
  next: string | null | undefined,
): string {
  return user.needs_onboarding ? onboardingPath(next) : safeNextPath(next);
}

export function shouldRedirectToOnboarding(
  user: { needs_onboarding: boolean } | null,
  pathname: string,
): boolean {
  if (!user?.needs_onboarding) return false;
  return !ONBOARDING_EXEMPT_PATHS.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

/** Text for the `?error=` code allauth appends to the callback URL when Google sign-in fails. */
export function signInErrorMessage(code: string | null): string | null {
  if (!code) return null;
  if (code === "cancelled") return "Google sign-in was cancelled. Try again when you're ready.";
  if (code === "account_locked") {
    return `This account is locked. If you think that's wrong, write to ${SUPPORT_EMAIL}.`;
  }
  if (code === "account_deleted") {
    return "This account was deleted, and the time to get it back is over.";
  }
  return "Google sign-in didn't complete. Please try again.";
}
