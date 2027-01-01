import { z } from "zod";
import { dateOfBirthSchema } from "./date-of-birth";

// Mirrors backend apps/users/services.py. The server re-checks everything, plus uniqueness
// and the blocklist; these rules only give early feedback.
export const USERNAME_MIN_LENGTH = 3;
export const USERNAME_MAX_LENGTH = 24;
export const USERNAME_PATTERN = /^[A-Za-z0-9_]+$/;
export const USERNAME_HINT = "3-24 letters, numbers, or underscores.";

export const usernameSchema = z
  .string()
  .trim()
  .min(USERNAME_MIN_LENGTH, `Use at least ${USERNAME_MIN_LENGTH} characters.`)
  .max(USERNAME_MAX_LENGTH, `Use ${USERNAME_MAX_LENGTH} characters or fewer.`)
  .regex(USERNAME_PATTERN, "Use only letters, numbers, and underscores.");

export const onboardingSchema = z.object({
  username: usernameSchema,
  avatarUrl: z.string().min(1, "Pick an avatar."),
  dateOfBirth: dateOfBirthSchema,
  acceptTerms: z
    .boolean()
    .refine((accepted) => accepted, "Accept the Terms of Service and Privacy Policy to continue."),
});

export type OnboardingFormValues = z.infer<typeof onboardingSchema>;
export type OnboardingField = keyof OnboardingFormValues;

export function isUsernameWellFormed(username: string): boolean {
  return usernameSchema.safeParse(username).success;
}
