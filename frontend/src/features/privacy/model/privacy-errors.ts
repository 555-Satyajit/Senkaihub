import { ApiRequestError } from "@/lib/api/errors";

/** Codes the server words for a developer, or not at all. The others keep its own message. */
const MESSAGES: Record<string, string> = {
  not_authenticated: "Your session ended. Sign in and try again.",
  not_found: "This account is no longer available.",
};

export function privacyErrorMessage(error: unknown): string {
  const body = error instanceof ApiRequestError ? error.body : null;
  return (
    (body && (MESSAGES[body.code] ?? body.message)) || "Something went wrong. Please try again."
  );
}
