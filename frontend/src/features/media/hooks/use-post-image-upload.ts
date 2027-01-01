"use client";

import {
  confirmPostUpload,
  fetchPostUploadStatus,
  startPostUpload,
  type PostUploadStatus,
} from "../api/media-api";
import { stateFromPostStatus, type ReadyPostImage } from "../model/post-upload-state";
import { useImageUpload, type ImageUploadSteps } from "./use-image-upload";

const POST_IMAGE: ImageUploadSteps<PostUploadStatus, ReadyPostImage> = {
  name: "post-upload",
  start: startPostUpload,
  confirm: confirmPostUpload,
  fetchStatus: fetchPostUploadStatus,
  toState: stateFromPostStatus,
};

/** Uploads one post image. See useImageUpload. */
export function usePostImageUpload() {
  return useImageUpload(POST_IMAGE);
}
