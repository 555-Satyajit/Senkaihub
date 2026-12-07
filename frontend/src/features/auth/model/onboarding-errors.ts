import { isApiErrorBody } from "@/lib/api/errors";
import type { OnboardingField } from "./onboarding-schema";

export type OnboardingSubmitError = { field: OnboardingField | "root"; message: string };

const FIELD_BY_CODE: Record<string, OnboardingField> = {
  invalid_username: "username",
  username_not_allowed: "username",
  username_taken: "username",
  invalid_avatar: "avatarUrl",
  terms_not_accepted: "acceptTerms",
};

const GENERIC_MESSAGE = "We couldn't save your profile. Check your connection and try again.";

/** Decides which form field should show a failed onboarding submit, and with what text. */
export function onboardingSubmitError(error: unknown): OnboardingSubmitError {
  if (!isApiErrorBody(error)) return { field: "root", message: GENERIC_MESSAGE };
  return { field: FIELD_BY_CODE[error.code] ?? "root", message: error.message };
}
