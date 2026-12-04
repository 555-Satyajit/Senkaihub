import type { OnboardingField } from "./onboarding-schema";

/** The API's shared error shape: {code, message, fields}. */
export interface ApiErrorBody {
  code: string;
  message: string;
}

export type OnboardingSubmitError = { field: OnboardingField | "root"; message: string };

const FIELD_BY_CODE: Record<string, OnboardingField> = {
  invalid_username: "username",
  username_not_allowed: "username",
  username_taken: "username",
  invalid_avatar: "avatarUrl",
  terms_not_accepted: "acceptTerms",
};

const GENERIC_MESSAGE = "We couldn't save your profile. Check your connection and try again.";

export function isApiErrorBody(error: unknown): error is ApiErrorBody {
  return (
    typeof error === "object" &&
    error !== null &&
    typeof (error as ApiErrorBody).code === "string" &&
    typeof (error as ApiErrorBody).message === "string"
  );
}

/** Decides which form field should show a failed onboarding submit, and with what text. */
export function onboardingSubmitError(error: unknown): OnboardingSubmitError {
  if (!isApiErrorBody(error)) return { field: "root", message: GENERIC_MESSAGE };
  return { field: FIELD_BY_CODE[error.code] ?? "root", message: error.message };
}
