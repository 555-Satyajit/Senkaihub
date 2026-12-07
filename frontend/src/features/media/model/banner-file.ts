import { ApiRequestError } from "@/lib/api/errors";

// Mirrors backend apps/media (services.py and images.py). The server re-checks everything.
export const BANNER_ACCEPT = "image/jpeg,image/png,image/webp";
export const BANNER_MAX_BYTES = 10 * 1024 * 1024;
export const BANNER_WIDTH = 1600;
export const BANNER_ASPECT = 4;
export const BANNER_MIN_WIDTH = 800;
export const BANNER_MIN_HEIGHT = 200;

const ACCEPTED_TYPES = new Set(BANNER_ACCEPT.split(","));
const GENERIC_MESSAGE = "The upload didn't finish. Check your connection and try again.";

/** Thrown when the browser can't read or prepare the chosen image. */
export class BannerPrepareError extends Error {}

/** Why this file can't be a banner, or null when it can be tried. */
export function bannerFileProblem(file: { type: string; size: number }): string | null {
  if (!ACCEPTED_TYPES.has(file.type)) return "Choose a JPEG, PNG, or WebP image.";
  if (file.size > BANNER_MAX_BYTES) return "Choose an image under 10 MB.";
  return null;
}

export interface BannerCrop {
  /** Source rectangle, centered, at a 4:1 aspect ratio. */
  sx: number;
  sy: number;
  sw: number;
  sh: number;
  /** Output size: the crop, shrunk to at most BANNER_WIDTH wide. */
  width: number;
  height: number;
}

/** The centered 4:1 crop for an image, or null when it's too small to be a banner. */
export function bannerCrop(imageWidth: number, imageHeight: number): BannerCrop | null {
  const sw = Math.min(imageWidth, imageHeight * BANNER_ASPECT);
  const sh = Math.floor(sw / BANNER_ASPECT);
  const width = Math.min(BANNER_WIDTH, sw);
  const height = Math.floor(width / BANNER_ASPECT);
  if (width < BANNER_MIN_WIDTH || height < BANNER_MIN_HEIGHT) return null;
  return {
    sx: Math.floor((imageWidth - sw) / 2),
    sy: Math.floor((imageHeight - sh) / 2),
    sw,
    sh,
    width,
    height,
  };
}

/** The message to show when any step of a banner upload fails. */
export function bannerUploadErrorMessage(error: unknown): string {
  if (error instanceof BannerPrepareError) return error.message;
  if (error instanceof ApiRequestError && error.body) return error.body.message;
  return GENERIC_MESSAGE;
}
