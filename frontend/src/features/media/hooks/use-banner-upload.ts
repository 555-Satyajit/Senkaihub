"use client";

import { useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  confirmBannerUpload,
  fetchUploadStatus,
  startBannerUpload,
  uploadToR2,
} from "../api/media-api";
import { prepareBannerImage } from "../lib/prepare-image";
import { bannerFileProblem, bannerUploadErrorMessage } from "../model/banner-file";
import {
  isUploadBusy,
  stateFromStatus,
  statusPollInterval,
  type BannerUploadState,
} from "../model/banner-upload-state";

export const mediaKeys = {
  upload: (uploadId: string) => ["media", "upload", uploadId] as const,
};

/**
 * Runs one banner upload: prepare in the browser, PUT to R2, confirm, then poll until the
 * server's Celery task reports ready or failed.
 */
export function useBannerUpload() {
  const [localState, setLocalState] = useState<BannerUploadState>({ phase: "idle" });
  const [uploadId, setUploadId] = useState<string | null>(null);
  // Bumped by reset(), so an upload still in flight from before stops touching state.
  const generation = useRef(0);
  const processing = localState.phase === "processing" && uploadId !== null;

  const statusQuery = useQuery({
    queryKey: mediaKeys.upload(uploadId ?? ""),
    queryFn: async () => {
      const status = await fetchUploadStatus(uploadId!);
      // Still pending after our confirm means the server couldn't queue it; confirming re-queues.
      return status.status === "pending" ? confirmBannerUpload(uploadId!) : status;
    },
    enabled: processing,
    refetchInterval: (query) =>
      query.state.status === "error" ? false : statusPollInterval(query.state.data),
    retry: 2,
  });

  const state = processing ? stateFromStatus(statusQuery.data, statusQuery.isError) : localState;

  const upload = async (file: File) => {
    if (isUploadBusy(state)) return;
    const problem = bannerFileProblem(file);
    if (problem) {
      setLocalState({ phase: "failed", message: problem });
      return;
    }
    const attempt = ++generation.current;
    const stale = () => attempt !== generation.current;
    setUploadId(null);
    setLocalState({ phase: "preparing" });
    try {
      const banner = await prepareBannerImage(file);
      if (stale()) return;
      setLocalState({ phase: "uploading", progress: 0 });
      const slot = await startBannerUpload(banner);
      if (stale()) return;
      await uploadToR2(banner, slot, (progress) => {
        if (!stale()) setLocalState({ phase: "uploading", progress });
      });
      if (stale()) return;
      await confirmBannerUpload(slot.id);
      if (stale()) return;
      setUploadId(slot.id);
      setLocalState({ phase: "processing" });
    } catch (error) {
      if (!stale()) setLocalState({ phase: "failed", message: bannerUploadErrorMessage(error) });
    }
  };

  const reset = () => {
    generation.current += 1;
    setUploadId(null);
    setLocalState({ phase: "idle" });
  };

  return { state, upload, reset };
}

export type BannerUpload = ReturnType<typeof useBannerUpload>;
