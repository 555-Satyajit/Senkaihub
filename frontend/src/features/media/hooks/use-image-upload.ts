"use client";

import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  uploadToR2,
  type ClanUploadSlot,
  type ClanUploadStatus,
  type PostUploadSlot,
  type PostUploadStatus,
} from "../api/media-api";
import { imageFileProblem, uploadErrorMessage } from "../model/image-file";
import { postStatusPollInterval, type UnfinishedUpload } from "../model/post-upload-state";

/** What differs between the kinds of image: which endpoints to call and what the result holds. */
export interface ImageUploadSteps<Status, Ready> {
  name: string;
  start: (file: File) => Promise<PostUploadSlot | ClanUploadSlot>;
  confirm: (uploadId: string) => Promise<Status>;
  fetchStatus: (uploadId: string) => Promise<Status>;
  toState: (status: Status | undefined, checkFailed: boolean) => UnfinishedUpload | Ready;
}

/**
 * Uploads one image: PUT the original file to R2, confirm, then poll until the server has
 * scanned and converted it. The file is never re-encoded here, because the scanners need its
 * metadata. Starting another upload abandons the current one; the server deletes unused uploads.
 */
export function useImageUpload<Status extends PostUploadStatus | ClanUploadStatus, Ready>(
  steps: ImageUploadSteps<Status, Ready>,
) {
  const [localState, setLocalState] = useState<UnfinishedUpload>({ phase: "idle" });
  const [uploadId, setUploadId] = useState<string | null>(null);
  const current = useRef<AbortController | null>(null);
  const lastFile = useRef<File | null>(null);
  const processing = localState.phase === "processing" && uploadId !== null;

  useEffect(() => () => current.current?.abort(), []);

  const statusQuery = useQuery({
    queryKey: ["media", steps.name, uploadId ?? ""],
    queryFn: async () => {
      const status = await steps.fetchStatus(uploadId!);
      // Still pending after our confirm means the server couldn't queue it; confirming re-queues.
      return status.status === "pending" ? steps.confirm(uploadId!) : status;
    },
    enabled: processing,
    refetchInterval: (query) =>
      query.state.status === "error"
        ? false
        : postStatusPollInterval(query.state.data, query.state.dataUpdateCount),
    retry: 2,
  });

  // While a check is being repeated, the earlier failure no longer counts.
  const checkFailed = statusQuery.isError && !statusQuery.isFetching;
  const state = processing ? steps.toState(statusQuery.data, checkFailed) : localState;

  const run = async (file: File, signal: AbortSignal) => {
    try {
      const slot = await steps.start(file);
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
      await steps.confirm(slot.id);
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
    lastFile.current = null;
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
    lastFile.current = file;
    setLocalState({ phase: "uploading", progress: 0 });
    void run(file, controller.signal);
    return null;
  };

  /** After a failure: checks again if only the status check failed, otherwise uploads the file again. */
  const retry = () => {
    if (processing && checkFailed) void statusQuery.refetch();
    else if (lastFile.current) start(lastFile.current);
  };

  return { state, start, retry, reset };
}
