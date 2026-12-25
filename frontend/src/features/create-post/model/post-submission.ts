import type { PostUploadState } from "@/features/media";
import { ApiRequestError } from "@/lib/api/errors";

export interface PostSubmission {
  key: string;
  uploadId: string | null;
}

/**
 * The submission to send: the previous one when this is a retry with the same image, so the
 * server recognises its Idempotency-Key and can't create a second post. Another image is another
 * post, with its own key.
 */
export function submissionFor(
  previous: PostSubmission | null,
  uploadId: string | null,
  newKey: () => string,
): PostSubmission {
  return previous && previous.uploadId === uploadId ? previous : { key: newKey(), uploadId };
}

/** The upload expired or was already used, so only choosing the image again can help. */
export function needsImageAgain(error: unknown): boolean {
  return error instanceof ApiRequestError && error.body?.code === "invalid_image_upload";
}

export const IMAGE_AGAIN_MESSAGE =
  "Your image can’t be used any more, so it was removed. Add it again, then post. Your text is still here.";

/** An attached image must be ready: a failed one is never dropped from the post silently. */
export function canSubmitPost(post: {
  title: string;
  text: string;
  isOverLimit: boolean;
  upload: PostUploadState["phase"];
}): boolean {
  if (!post.title.trim() || post.isOverLimit) return false;
  if (post.upload === "idle") return Boolean(post.text.trim());
  return post.upload === "ready";
}
