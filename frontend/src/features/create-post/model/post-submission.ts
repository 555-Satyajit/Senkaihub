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

interface PostContent {
  title: string;
  caption: string;
  provenance: string;
  source_url: string;
  audience: string;
  clan_slug: string | null;
  vault_id: number | null;
  unlock_unit: number | null;
}

/**
 * A retry returns the post the first attempt created. If the form was edited in between, those edits
 * aren't in it, and the user has to be told.
 */
export function isEarlierVersion(created: PostContent, sent: PostContent): boolean {
  const fields = [
    "title",
    "caption",
    "provenance",
    "source_url",
    "audience",
    "clan_slug",
    "vault_id",
    "unlock_unit",
  ] as const;
  return fields.some((field) => created[field] !== sent[field]);
}

/** What to say about an earlier version. Who can see it comes first: that can't be edited. */
export function earlierVersionText(created: PostContent, sent: PostContent): string {
  if (created.audience === "public" && sent.audience === "clan") {
    return "It went out as a public post, so everyone can see it. Delete it if it was only for your clan.";
  }
  if (
    created.audience !== sent.audience ||
    created.clan_slug !== sent.clan_slug ||
    created.vault_id !== sent.vault_id
  ) {
    return "It went where you first sent it, and that can’t be changed. Delete it to post it somewhere else.";
  }
  if (created.unlock_unit !== sent.unlock_unit) {
    return `It’s marked safe after ${created.unlock_unit}, as you first sent it, and that can’t be changed. Delete it if that spoils something.`;
  }
  return "Your latest changes weren’t saved. You can still edit its title and text.";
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
