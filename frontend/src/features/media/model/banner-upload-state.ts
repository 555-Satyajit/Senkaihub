import type { UploadStatus } from "../api/media-api";

export type BannerUploadState =
  | { phase: "idle" }
  | { phase: "preparing" }
  | { phase: "uploading"; progress: number }
  | { phase: "processing" }
  | { phase: "ready"; bannerUrl: string }
  | { phase: "failed"; message: string };

const STATUS_CHECK_FAILED = "We couldn't check on your upload. Try again.";

/** While processing, the server's status decides what the user sees next. */
export function stateFromStatus(status: UploadStatus | undefined, checkFailed: boolean): BannerUploadState {
  if (checkFailed) return { phase: "failed", message: STATUS_CHECK_FAILED };
  if (status?.status === "ready" && status.banner_url) {
    return { phase: "ready", bannerUrl: status.banner_url };
  }
  if (status?.status === "failed" || status?.status === "discarded") {
    return { phase: "failed", message: status.error_message ?? STATUS_CHECK_FAILED };
  }
  return { phase: "processing" };
}

export function isUploadBusy(state: BannerUploadState): boolean {
  return state.phase === "preparing" || state.phase === "uploading" || state.phase === "processing";
}

/** Poll every second until the server reports a final state. */
export function statusPollInterval(status: UploadStatus | undefined): number | false {
  return status && status.status !== "pending" && status.status !== "processing" ? false : 1000;
}
