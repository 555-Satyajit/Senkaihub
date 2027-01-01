import { isApiErrorBody } from "@/lib/api/errors";
import type { OnboardingField } from "./onboarding-schema";

export type OnboardingSubmitError = { field: OnboardingField | "root"; message: string };

const FIELD_BY_CODE: Record<string, OnboardingField> = {
  invalid_username: "username",
  username_not_allowed: "username",
  username_taken: "username",
  invalid_avatar: "avatarUrl",
  terms_not_accepted: "acceptTerms",
  invalid_date_of_birth: "dateOfBirth",
};

const GENERIC_MESSAGE = "We couldn't save your profile. Check your connection and try again.";

export interface AccountRefusal {
  message: string;
  /** The account is still there. Otherwise it was erased. */
  isLocked: boolean;
}

/** Set when the person is too young. The server has then already ended the session. */
export function accountRefusal(error: unknown): AccountRefusal | null {
  if (!isApiErrorBody(error)) return null;
  const isLocked = error.code === "account_locked";
  if (!isLocked && error.code !== "under_minimum_age") return null;
  return { message: error.message, isLocked };
}

/** Decides which form field should show a failed onboarding submit, and with what text. */
export function onboardingSubmitError(error: unknown): OnboardingSubmitError {
  if (!isApiErrorBody(error)) return { field: "root", message: GENERIC_MESSAGE };
  return { field: FIELD_BY_CODE[error.code] ?? "root", message: error.message };
}
