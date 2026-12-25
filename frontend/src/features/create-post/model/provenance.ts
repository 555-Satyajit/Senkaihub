import { isWebUrl } from "@/lib/web-url";
import type { CreatePostPayload } from "../api/create-post-api";

export type Provenance = NonNullable<CreatePostPayload["provenance"]>;

export const PROVENANCE_OPTIONS: readonly { value: Provenance; label: string; help: string }[] = [
  { value: "original", label: "Original", help: "You drew it, fan art included" },
  { value: "repost", label: "Repost", help: "Someone else made it. Credit the artist" },
  { value: "ai_assisted", label: "AI-assisted", help: "You made it with some help from AI" },
  { value: "ai_generated", label: "AI-generated", help: "AI made most or all of it" },
];

export interface ProvenanceDraft {
  /** Null until the user picks one; from then on nothing changes it for them. */
  choice: Provenance | null;
  sourceUrl: string;
}

export const EMPTY_PROVENANCE: ProvenanceDraft = { choice: null, sourceUrl: "" };

/** What the post will be marked as: the user's choice, or a guess from the file until they make one. */
export function provenanceOf(draft: ProvenanceDraft, aiMetadataDetected: boolean): Provenance {
  return draft.choice ?? (aiMetadataDetected ? "ai_generated" : "original");
}

/** Why the source link can't be sent, or null. Only reposts have one. */
export function sourceUrlProblem(provenance: Provenance, sourceUrl: string): string | null {
  if (provenance !== "repost") return null;
  const url = sourceUrl.trim();
  if (!url) return "Add a link to the original artwork.";
  return isWebUrl(url) ? null : "Enter a full public link, starting with https://.";
}

/** A link typed before switching away from Repost stays in the form, but is never sent. */
export function provenancePayload(
  provenance: Provenance,
  sourceUrl: string,
): { provenance: Provenance; source_url: string } {
  return { provenance, source_url: provenance === "repost" ? sourceUrl.trim() : "" };
}
