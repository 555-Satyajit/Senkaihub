import type { ApiPostCategory } from "../api/create-post-api";
import type { Provenance } from "./provenance";

type GalleryCategory = Pick<ApiPostCategory, "is_gallery_eligible" | "is_ai_category">;

/**
 * A post may opt into The Apex Art Gallery only when its selected category is
 * gallery-eligible, an image is attached that could still be used, and its provenance may
 * compete: originals anywhere, AI work only in AI categories, reposts never. The backend enforces the same rule on POST /api/posts/ (returning 422 otherwise).
 */
export function canEnterApexGallery(
  category: GalleryCategory | null | undefined,
  hasUsableImage: boolean,
  provenance: Provenance
): boolean {
  if (!category?.is_gallery_eligible || !hasUsableImage || provenance === "repost") return false;
  return provenance === "original" || Boolean(category.is_ai_category);
}

/** AI work in a category that is open to other art: worth explaining, so the switch isn't just gone. */
export function needsAiCategory(
  category: GalleryCategory | null | undefined,
  hasUsableImage: boolean,
  provenance: Provenance
): boolean {
  return (
    canEnterApexGallery(category, hasUsableImage, "original") &&
    provenance !== "repost" &&
    !canEnterApexGallery(category, hasUsableImage, provenance)
  );
}
