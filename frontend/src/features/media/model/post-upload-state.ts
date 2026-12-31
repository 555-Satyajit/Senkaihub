import type { ClanUploadStatus, PostUploadStatus, ProofUploadStatus } from "../api/media-api";

/** An upload before the server has accepted the image. */
export type UnfinishedUpload =
  | { phase: "idle" }
  | { phase: "uploading"; progress: number }
  | { phase: "processing" }
  /** `canRetry`: the same file may work on another try. */
  | { phase: "failed"; message: string; canRetry: boolean };

export interface ReadyClanImage {
  phase: "ready";
  uploadId: string;
  imageUrl: string;
}

export interface ReadyPostImage extends ReadyClanImage {
  thumbnailUrl: string;
  blurDataUrl: string;
  /** The file carries an AI generator's tags. */
  aiMetadataDetected: boolean;
}

export type PostUploadState = UnfinishedUpload | ReadyPostImage;
export type ClanUploadState = UnfinishedUpload | ReadyClanImage;

export const STATUS_CHECK_FAILED = "We couldn't check on your upload. Try again.";

/** The server looked at the file and said no, so sending it again can't help. */
const FINAL_ERRORS = new Set([
  "nsfw_rejected",
  "invalid_image",
  "image_too_small",
  "image_too_large",
  "file_too_large",
]);

/** The failure to show for an upload the server gave up on, or null while it hasn't. */
export function uploadFailure(
  status: PostUploadStatus | ProofUploadStatus | ClanUploadStatus | undefined,
) {
  if (status?.status !== "failed" && status?.status !== "discarded") return null;
  return {
    phase: "failed" as const,
    message: status.error_message ?? STATUS_CHECK_FAILED,
    canRetry: !FINAL_ERRORS.has(status.error_code ?? ""),
  };
}

/**
 * While processing, the server's status decides what the user sees next. A final status stays, even
 * if a later check fails.
 */
export function stateFromPostStatus(
  status: PostUploadStatus | undefined,
  checkFailed: boolean,
): PostUploadState {
  if (status?.status === "ready" && status.image_url) {
    return {
      phase: "ready",
      uploadId: status.id,
      imageUrl: status.image_url,
      thumbnailUrl: status.thumbnail_url ?? "",
      blurDataUrl: status.blur_data_url ?? "",
      aiMetadataDetected: status.ai_metadata_detected,
    };
  }
  return stateWhileNotReady(status, checkFailed);
}

export function stateFromClanStatus(
  status: ClanUploadStatus | undefined,
  checkFailed: boolean,
): ClanUploadState {
  if (status?.status === "ready" && status.image_url) {
    return { phase: "ready", uploadId: status.id, imageUrl: status.image_url };
  }
  return stateWhileNotReady(status, checkFailed);
}

function stateWhileNotReady(
  status: PostUploadStatus | ClanUploadStatus | undefined,
  checkFailed: boolean,
): UnfinishedUpload {
  const failure = uploadFailure(status);
  if (failure) return failure;
  if (checkFailed) return { phase: "failed", message: STATUS_CHECK_FAILED, canRetry: true };
  return { phase: "processing" };
}

export function isPostUploadBusy(state: PostUploadState | ClanUploadState): boolean {
  return state.phase === "uploading" || state.phase === "processing";
}

const FIRST_POLL_MS = 1000;
const SLOWEST_POLL_MS = 5000;

/** How long to wait before the next status check: 1s at first, then slower, up to 5s. */
export function statusPollDelay(checksDone: number): number {
  return Math.min(FIRST_POLL_MS * 1.5 ** Math.max(0, checksDone - 1), SLOWEST_POLL_MS);
}

export function postStatusPollInterval(
  status: PostUploadStatus | ClanUploadStatus | undefined,
  checksDone: number,
): number | false {
  if (status && status.status !== "pending" && status.status !== "processing") return false;
  return statusPollDelay(checksDone);
}
