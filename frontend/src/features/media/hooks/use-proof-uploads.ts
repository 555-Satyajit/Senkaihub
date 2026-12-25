"use client";

import { useEffect, useRef, useState } from "react";
import {
  confirmProofUpload,
  fetchProofUploadStatus,
  startProofUpload,
  uploadToR2,
} from "../api/media-api";
import { imageFileProblem, uploadErrorMessage } from "../model/image-file";
import { waitForProof, type ProofUploadState } from "../model/proof-upload";

export interface ProofImage {
  key: number;
  file: File;
  /** A local object URL: the server never gives out a link to a proof. */
  previewUrl: string;
  state: ProofUploadState;
}

function waitUnlessAborted(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) return reject(signal.reason);
    const timer = setTimeout(resolve, ms);
    signal.addEventListener(
      "abort",
      () => {
        clearTimeout(timer);
        reject(signal.reason);
      },
      { once: true },
    );
  });
}

async function uploadProof(
  file: File,
  signal: AbortSignal,
  onState: (state: ProofUploadState) => void,
): Promise<ProofUploadState> {
  const slot = await startProofUpload(file);
  await uploadToR2(file, slot, (progress) => onState({ phase: "uploading", progress }), signal);
  await confirmProofUpload(slot.id);
  onState({ phase: "processing" });
  return waitForProof(
    slot.id,
    async () => {
      const status = await fetchProofUploadStatus(slot.id);
      // Still pending after our confirm means the server couldn't queue it; confirming re-queues.
      return status.status === "pending" ? confirmProofUpload(slot.id) : status;
    },
    (ms) => waitUnlessAborted(ms, signal),
  );
}

/**
 * Uploads up to `max` private proof images side by side. Removing one, or unmounting, cancels its
 * upload; the server deletes uploads nobody submits.
 */
export function useProofUploads(max: number) {
  const [images, setImages] = useState<ProofImage[]>([]);
  const running = useRef(new Map<number, { controller: AbortController; previewUrl: string }>());
  const nextKey = useRef(0);

  useEffect(() => {
    const current = running.current;
    return () => {
      for (const { controller, previewUrl } of current.values()) {
        controller.abort();
        URL.revokeObjectURL(previewUrl);
      }
      current.clear();
    };
  }, []);

  const run = (key: number, file: File, previewUrl: string) => {
    const controller = new AbortController();
    running.current.set(key, { controller, previewUrl });
    const setState = (state: ProofUploadState) => {
      if (controller.signal.aborted) return;
      setImages((all) => all.map((image) => (image.key === key ? { ...image, state } : image)));
    };
    uploadProof(file, controller.signal, setState).then(setState, (error: unknown) =>
      setState({ phase: "failed", message: uploadErrorMessage(error), canRetry: true }),
    );
  };

  /** Starts uploading the files that fit and returns why any were left out, or null. */
  const add = (files: readonly File[]): string | null => {
    const usable = files.filter((file) => !imageFileProblem(file));
    const accepted = usable.slice(0, max - images.length).map((file) => ({
      key: nextKey.current++,
      file,
      previewUrl: URL.createObjectURL(file),
      state: { phase: "uploading", progress: 0 } satisfies ProofUploadState,
    }));
    setImages((all) => [...all, ...accepted]);
    for (const { key, file, previewUrl } of accepted) run(key, file, previewUrl);

    if (accepted.length < usable.length) return `You can add up to ${max} images.`;
    const refused = files.find((file) => imageFileProblem(file));
    return refused ? `${refused.name}: ${imageFileProblem(refused)}` : null;
  };

  const remove = (key: number) => {
    const entry = running.current.get(key);
    entry?.controller.abort();
    if (entry) URL.revokeObjectURL(entry.previewUrl);
    running.current.delete(key);
    setImages((all) => all.filter((image) => image.key !== key));
  };

  const retry = (key: number) => {
    const image = images.find((candidate) => candidate.key === key);
    if (!image) return;
    setImages((all) =>
      all.map((other) =>
        other.key === key ? { ...other, state: { phase: "uploading", progress: 0 } } : other,
      ),
    );
    run(key, image.file, image.previewUrl);
  };

  return { images, add, remove, retry };
}
