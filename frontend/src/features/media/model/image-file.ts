import { ApiRequestError } from "@/lib/api/errors";

// Mirrors backend apps/media/services.py. The server re-checks everything.
export const IMAGE_ACCEPT = "image/jpeg,image/png,image/webp";
export const IMAGE_MAX_BYTES = 10 * 1024 * 1024;

const ACCEPTED_TYPES = new Set(IMAGE_ACCEPT.split(","));

/** Why this file can't be uploaded, or null when it can be tried. */
export function imageFileProblem(file: { type: string; size: number }): string | null {
  if (!ACCEPTED_TYPES.has(file.type)) return "Choose a JPEG, PNG, or WebP image.";
  if (file.size > IMAGE_MAX_BYTES) return "Choose an image under 10 MB.";
  return null;
}

/** The API's message for a failed upload, or a generic one when it never answered. */
export function uploadErrorMessage(error: unknown): string {
  if (error instanceof ApiRequestError && error.body) return error.body.message;
  return "The upload didn't finish. Check your connection and try again.";
}
