import type { ApiPostCategory } from "../api/create-post-api";
import type { Provenance } from "./provenance";

/**
 * A post may opt into The Apex Art Gallery only when its selected category is
 * gallery-eligible, an image is attached that could still be used, and it isn't a repost. The
 * backend enforces the same rule on POST /api/posts/ (returning 422 otherwise).
 */
export function canEnterApexGallery(
  category: Pick<ApiPostCategory, "is_gallery_eligible"> | null | undefined,
  hasUsableImage: boolean,
  provenance: Provenance
): boolean {
  return Boolean(category?.is_gallery_eligible) && hasUsableImage && provenance !== "repost";
}
