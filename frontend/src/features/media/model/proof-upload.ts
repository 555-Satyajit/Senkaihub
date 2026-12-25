import type { ProofUploadStatus } from "../api/media-api";
import { STATUS_CHECK_FAILED, statusPollDelay, uploadFailure } from "./post-upload-state";

/** Proofs are private, so a ready one has an id and no URL. */
export type ProofUploadState =
  | { phase: "uploading"; progress: number }
  | { phase: "processing" }
  | { phase: "ready"; uploadId: string }
  /** `canRetry`: the same file may work on another try. */
  | { phase: "failed"; message: string; canRetry: boolean };

const FAILED_CHECKS_ALLOWED = 2;

/** Checks an upload until the server is done with it. `check` and `wait` reject once cancelled. */
export async function waitForProof(
  uploadId: string,
  check: () => Promise<ProofUploadStatus>,
  wait: (ms: number) => Promise<void>,
): Promise<ProofUploadState> {
  let failedInARow = 0;
  for (let checksDone = 0; ; checksDone++) {
    await wait(statusPollDelay(checksDone));
    try {
      const status = await check();
      failedInARow = 0;
      if (status.status === "ready") return { phase: "ready", uploadId };
      const failure = uploadFailure(status);
      if (failure) return failure;
    } catch {
      if (++failedInARow > FAILED_CHECKS_ALLOWED) {
        return { phase: "failed", message: STATUS_CHECK_FAILED, canRetry: true };
      }
    }
  }
}
