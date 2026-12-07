import Uppy from "@uppy/core";
import AwsS3 from "@uppy/aws-s3";
import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

export type BannerUploadSlot = components["schemas"]["BannerUploadStartOut"];
export type UploadStatus = components["schemas"]["UploadStatusOut"];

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
 * signed for this file's exact type and size, so Uppy only needs it handed back.
 */
export async function uploadToR2(
  file: Blob,
  slot: BannerUploadSlot,
  onProgress: (fraction: number) => void,
): Promise<void> {
  const uppy = new Uppy({ autoProceed: false });
  uppy.use(AwsS3, {
    shouldUseMultipart: false,
    signRequest: () => ({ url: slot.upload_url, headers: slot.headers }),
  });
  uppy.on("upload-progress", (_file, progress) => {
    if (progress.bytesTotal) onProgress(progress.bytesUploaded / progress.bytesTotal);
  });
  try {
    uppy.addFile({ name: "banner", type: file.type, data: file });
    const result = await uppy.upload();
    if (!result || result.failed?.length) throw new Error("R2 upload failed");
  } finally {
    uppy.destroy();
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
