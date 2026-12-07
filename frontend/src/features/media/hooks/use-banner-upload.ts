"use client";

import { useState } from "react";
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
  const processing = localState.phase === "processing" && uploadId !== null;

  const statusQuery = useQuery({
    queryKey: mediaKeys.upload(uploadId ?? ""),
    queryFn: () => fetchUploadStatus(uploadId!),
    enabled: processing,
    refetchInterval: (query) => statusPollInterval(query.state.data),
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
    setUploadId(null);
    setLocalState({ phase: "preparing" });
    try {
      const banner = await prepareBannerImage(file);
      setLocalState({ phase: "uploading", progress: 0 });
      const slot = await startBannerUpload(banner);
      await uploadToR2(banner, slot, (progress) => setLocalState({ phase: "uploading", progress }));
      await confirmBannerUpload(slot.id);
      setUploadId(slot.id);
      setLocalState({ phase: "processing" });
    } catch (error) {
      setLocalState({ phase: "failed", message: bannerUploadErrorMessage(error) });
    }
  };

  const reset = () => {
    setUploadId(null);
    setLocalState({ phase: "idle" });
  };

  return { state, upload, reset };
}

export type BannerUpload = ReturnType<typeof useBannerUpload>;
