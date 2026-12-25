import { ApiRequestError } from "@/lib/api/errors";
import type { ProofUploadState } from "@/features/media";
import type { ProofPayload } from "../api/proof-api";

export type { ProofPayload };

// Mirrors backend apps/posts/proof_services.py. The server re-checks everything.
export const MAX_PROOF_IMAGES = 3;
export const PROOF_NOTE_MAX_LENGTH = 300;

interface VerifiablePost {
  author: { username: string };
  provenance?: string;
  imageUrl: string;
  isVerifiedOc?: boolean;
}

/** Only the author can ask, for an image post they marked as original. */
export function canVerifyPost(viewerUsername: string | null | undefined, post: VerifiablePost): boolean {
  return (
    Boolean(viewerUsername) &&
    viewerUsername === post.author.username &&
    post.provenance === "original" &&
    Boolean(post.imageUrl.trim()) &&
    !post.isVerifiedOc
  );
}

/** Why the proof can't be sent yet, or null. A failed image is never left out silently. */
export function proofImagesProblem(states: readonly ProofUploadState[]): string | null {
  if (states.length === 0) return "Add at least one image.";
  if (states.some((state) => state.phase === "failed")) {
    return "Try the failed images again or remove them.";
  }
  if (states.some((state) => state.phase !== "ready")) return "Wait for your images to finish uploading.";
  return null;
}

export function toProofPayload(states: readonly ProofUploadState[], note: string): ProofPayload {
  return {
    upload_ids: states.flatMap((state) => (state.phase === "ready" ? [state.uploadId] : [])),
    note: note.trim(),
  };
}

/** The proof's state changed elsewhere, so the dialog should show that instead of the form. */
export function isAlreadyDecided(error: unknown): boolean {
  return (
    error instanceof ApiRequestError &&
    ["proof_pending", "proof_approved"].includes(error.body?.code ?? "")
  );
}

export function proofErrorMessage(error: unknown): string {
  if (error instanceof ApiRequestError && error.body) return error.body.message;
  return "Your proof wasn’t sent. Check your connection and try again.";
}
