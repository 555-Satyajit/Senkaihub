import Uppy from "@uppy/core";
import AwsS3 from "@uppy/aws-s3";
import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

export type BannerUploadSlot = components["schemas"]["BannerUploadStartOut"];
export type UploadStatus = components["schemas"]["UploadStatusOut"];
export type PostUploadSlot = components["schemas"]["PostUploadStartOut"];
export type PostUploadStatus = components["schemas"]["PostUploadStatusOut"];
export type ProofUploadSlot = components["schemas"]["ProofUploadStartOut"];
export type ProofUploadStatus = components["schemas"]["ProofUploadStatusOut"];
export type ClanUploadSlot = components["schemas"]["ClanUploadStartOut"];
export type ClanUploadStatus = components["schemas"]["ClanUploadStatusOut"];
export type ClanImageKind = components["schemas"]["ClanUploadIn"]["kind"];

/** Asks the API for a presigned R2 URL the browser can PUT the prepared banner to. */
export async function startBannerUpload(file: Blob): Promise<BannerUploadSlot> {
  const { data, error, response } = await apiClient.POST("/api/media/banner-uploads", {
    body: { content_type: file.type, size: file.size },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/**
 * Uploads straight to R2 with Uppy; the file never passes through our servers. The URL was
 * signed for this file's exact type and size, so Uppy only needs it handed back. Aborting
 * `signal` stops the transfer and rejects.
 */
export async function uploadToR2(
  file: Blob,
  slot: BannerUploadSlot | PostUploadSlot | ProofUploadSlot | ClanUploadSlot,
  onProgress: (fraction: number) => void,
  signal?: AbortSignal,
): Promise<void> {
  const uppy = new Uppy({ autoProceed: false });
  uppy.use(AwsS3, {
    shouldUseMultipart: false,
    signRequest: () => ({ url: slot.upload_url, headers: slot.headers }),
  });
  uppy.on("upload-progress", (_file, progress) => {
    if (progress.bytesTotal) onProgress(progress.bytesUploaded / progress.bytesTotal);
  });
  // Uppy doesn't promise to settle an upload it cancels, so the abort settles it here.
  const aborted = new Promise<never>((_resolve, reject) => {
    signal?.addEventListener("abort", () => reject(new Error("Upload cancelled")), { once: true });
  });
  aborted.catch(() => {}); // an abort after the upload settled is not an error
  try {
    signal?.throwIfAborted();
    uppy.addFile({ name: "image", type: file.type, data: file });
    const result = await Promise.race([uppy.upload(), aborted]);
    if (!result || result.failed?.length) throw new Error("R2 upload failed");
  } finally {
    uppy.destroy(); // also cancels a transfer that is still running
  }
}

export async function confirmBannerUpload(uploadId: string): Promise<UploadStatus> {
  const { data, error, response } = await apiClient.POST(
    "/api/media/banner-uploads/{upload_id}/confirm",
    { params: { path: { upload_id: uploadId } } },
  );
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchUploadStatus(uploadId: string): Promise<UploadStatus> {
  const { data, error, response } = await apiClient.GET("/api/media/banner-uploads/{upload_id}", {
    params: { path: { upload_id: uploadId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** Asks the API for a presigned R2 URL the browser can PUT a post's original image to. */
export async function startPostUpload(file: Blob): Promise<PostUploadSlot> {
  const { data, error, response } = await apiClient.POST("/api/media/post-uploads", {
    body: { content_type: file.type, size: file.size },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function confirmPostUpload(uploadId: string): Promise<PostUploadStatus> {
  const { data, error, response } = await apiClient.POST(
    "/api/media/post-uploads/{upload_id}/confirm",
    { params: { path: { upload_id: uploadId } } },
  );
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchPostUploadStatus(uploadId: string): Promise<PostUploadStatus> {
  const { data, error, response } = await apiClient.GET("/api/media/post-uploads/{upload_id}", {
    params: { path: { upload_id: uploadId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** Asks the API for a presigned URL to PUT a private proof image to. */
export async function startProofUpload(file: Blob): Promise<ProofUploadSlot> {
  const { data, error, response } = await apiClient.POST("/api/media/proof-uploads", {
    body: { content_type: file.type, size: file.size },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function confirmProofUpload(uploadId: string): Promise<ProofUploadStatus> {
  const { data, error, response } = await apiClient.POST(
    "/api/media/proof-uploads/{upload_id}/confirm",
    { params: { path: { upload_id: uploadId } } },
  );
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchProofUploadStatus(uploadId: string): Promise<ProofUploadStatus> {
  const { data, error, response } = await apiClient.GET("/api/media/proof-uploads/{upload_id}", {
    params: { path: { upload_id: uploadId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** Asks the API for a presigned R2 URL to PUT a clan's crest or banner to. */
export async function startClanUpload(kind: ClanImageKind, file: Blob): Promise<ClanUploadSlot> {
  const { data, error, response } = await apiClient.POST("/api/media/clan-uploads", {
    body: { kind, content_type: file.type, size: file.size },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function confirmClanUpload(uploadId: string): Promise<ClanUploadStatus> {
  const { data, error, response } = await apiClient.POST(
    "/api/media/clan-uploads/{upload_id}/confirm",
    { params: { path: { upload_id: uploadId } } },
  );
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchClanUploadStatus(uploadId: string): Promise<ClanUploadStatus> {
  const { data, error, response } = await apiClient.GET("/api/media/clan-uploads/{upload_id}", {
    params: { path: { upload_id: uploadId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}
