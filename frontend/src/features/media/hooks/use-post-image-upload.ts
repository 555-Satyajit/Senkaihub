"use client";

import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  confirmPostUpload,
  fetchPostUploadStatus,
  startPostUpload,
  uploadToR2,
} from "../api/media-api";
import { imageFileProblem, uploadErrorMessage } from "../model/image-file";
import {
  postStatusPollInterval,
  stateFromPostStatus,
  type PostUploadState,
} from "../model/post-upload-state";

const postUploadKey = (uploadId: string) => ["media", "post-upload", uploadId] as const;

/**
 * Uploads one post image: PUT the original file to R2, confirm, then poll until the server has
 * scanned and converted it. The file is never re-encoded here, because the scanners need its
 * metadata. Starting another upload abandons the current one; the server deletes unused uploads.
 */
export function usePostImageUpload() {
  const [localState, setLocalState] = useState<PostUploadState>({ phase: "idle" });
  const [uploadId, setUploadId] = useState<string | null>(null);
  const current = useRef<AbortController | null>(null);
  const processing = localState.phase === "processing" && uploadId !== null;

  useEffect(() => () => current.current?.abort(), []);

  const statusQuery = useQuery({
    queryKey: postUploadKey(uploadId ?? ""),
    queryFn: async () => {
      const status = await fetchPostUploadStatus(uploadId!);
      // Still pending after our confirm means the server couldn't queue it; confirming re-queues.
      return status.status === "pending" ? confirmPostUpload(uploadId!) : status;
    },
    enabled: processing,
    refetchInterval: (query) =>
      query.state.status === "error"
        ? false
        : postStatusPollInterval(query.state.data, query.state.dataUpdateCount),
    retry: 2,
  });

  const state = processing
    ? stateFromPostStatus(statusQuery.data, statusQuery.isError)
    : localState;

  const run = async (file: File, signal: AbortSignal) => {
    try {
      const slot = await startPostUpload(file);
      if (signal.aborted) return;
      await uploadToR2(
        file,
        slot,
        (progress) => {
          if (!signal.aborted) setLocalState({ phase: "uploading", progress });
        },
        signal,
      );
      if (signal.aborted) return;
      await confirmPostUpload(slot.id);
      if (signal.aborted) return;
      setUploadId(slot.id);
      setLocalState({ phase: "processing" });
    } catch (error) {
      if (signal.aborted) return;
      setLocalState({ phase: "failed", message: uploadErrorMessage(error), canRetry: true });
    }
  };

  const reset = () => {
    current.current?.abort();
    current.current = null;
    setUploadId(null);
    setLocalState({ phase: "idle" });
  };

  /** Starts uploading, or returns why the file can't be used and leaves the current upload alone. */
  const start = (file: File): string | null => {
    const problem = imageFileProblem(file);
    if (problem) return problem;
    reset();
    const controller = new AbortController();
    current.current = controller;
    setLocalState({ phase: "uploading", progress: 0 });
    void run(file, controller.signal);
    return null;
  };

  return { state, start, reset };
}
