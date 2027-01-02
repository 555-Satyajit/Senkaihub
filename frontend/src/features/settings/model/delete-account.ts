import type { ClanConfirmation } from "@/features/clans";
import { isApiErrorBody } from "@/lib/api/errors";

export function deleteAccountConfirmation(
  username: string,
  onConfirm: (username: string) => Promise<boolean>,
): ClanConfirmation {
  return {
    title: "Delete your account?",
    text:
      "Your profile, posts and comments are hidden at once, and you are signed out everywhere. " +
      "After 30 days all of it is erased for good. Sign in before then to keep your account. " +
      "If you want a copy of your data, download it first.",
    confirmLabel: "Delete account",
    mustType: username,
    onConfirm,
  };
}

export function deletionErrorMessage(error: unknown): string {
  return isApiErrorBody(error)
    ? error.message
    : "We couldn't delete your account. Check your connection and try again.";
}
