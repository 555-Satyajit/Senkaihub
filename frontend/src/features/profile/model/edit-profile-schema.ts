import { z } from "zod";
import type { Profile, ProfileUpdatePayload } from "../api/profile-api";

// Mirrors the User model limits in backend apps/users/models.py. The server re-checks
// everything, plus the blocklist and the allowed avatars/banners.
export const DISPLAY_NAME_MAX_LENGTH = 50;
export const BIO_MAX_LENGTH = 300;

export const editProfileSchema = z.object({
  displayName: z
    .string()
    .trim()
    .max(DISPLAY_NAME_MAX_LENGTH, `Use ${DISPLAY_NAME_MAX_LENGTH} characters or fewer.`),
  bio: z.string().trim().max(BIO_MAX_LENGTH, `Use ${BIO_MAX_LENGTH} characters or fewer.`),
  avatarUrl: z.string(),
  bannerUrl: z.string(),
});

export type EditProfileValues = z.infer<typeof editProfileSchema>;
export type EditProfileField = keyof EditProfileValues;

export function editProfileDefaults(profile: Profile): EditProfileValues {
  return {
    displayName: profile.display_name,
    bio: profile.bio,
    avatarUrl: profile.avatar_url,
    bannerUrl: profile.banner_url,
  };
}

/** The PATCH body for an edit: only the fields that changed, so untouched fields are never re-sent. */
export function toProfileUpdate(
  initial: EditProfileValues,
  values: EditProfileValues,
): ProfileUpdatePayload {
  const payload: ProfileUpdatePayload = {};
  if (values.displayName !== initial.displayName) payload.display_name = values.displayName;
  if (values.bio !== initial.bio) payload.bio = values.bio;
  if (values.avatarUrl !== initial.avatarUrl) payload.avatar_url = values.avatarUrl;
  if (values.bannerUrl !== initial.bannerUrl) payload.banner_url = values.bannerUrl;
  return payload;
}
