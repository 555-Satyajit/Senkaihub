import { ApiRequestError } from "@/lib/api/errors";
import type { EditProfileField } from "./edit-profile-schema";

export type ProfileLoadState = "private" | "blocked" | "not_found" | "error";

/** Why a profile failed to load. Anything other than 403/404 is worth retrying. */
export function profileLoadState(error: unknown): ProfileLoadState {
  if (error instanceof ApiRequestError) {
    if (error.status === 403) return error.body?.code === "blocked_by_you" ? "blocked" : "private";
    if (error.status === 404) return "not_found";
  }
  return "error";
}

export type ProfileSaveError = { field: EditProfileField | "root"; message: string };

const GENERIC_SAVE_MESSAGE = "We couldn't save your profile. Check your connection and try again.";
const SIGNED_OUT_MESSAGE = "Your session has ended. Sign in again to save your profile.";

const FIELD_BY_CODE: Record<string, EditProfileField> = {
  display_name_not_allowed: "displayName",
  invalid_avatar: "avatarUrl",
  invalid_banner: "bannerUrl",
};

const FIELD_BY_API_FIELD: Record<string, EditProfileField> = {
  display_name: "displayName",
  bio: "bio",
  avatar_url: "avatarUrl",
  banner_url: "bannerUrl",
};

/** Decides which form field should show a failed profile save, and with what text. */
export function profileSaveError(error: unknown): ProfileSaveError {
  if (!(error instanceof ApiRequestError)) return { field: "root", message: GENERIC_SAVE_MESSAGE };
  if (error.status === 401) return { field: "root", message: SIGNED_OUT_MESSAGE };
  const body = error.body;
  if (!body) return { field: "root", message: GENERIC_SAVE_MESSAGE };

  for (const [apiField, messages] of Object.entries(body.fields ?? {})) {
    const field = FIELD_BY_API_FIELD[apiField];
    if (field) return { field, message: messages[0] ?? body.message };
  }
  return { field: FIELD_BY_CODE[body.code] ?? "root", message: body.message };
}
