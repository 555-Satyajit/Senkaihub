import { describe, expect, it } from "vitest";
import { canEnterApexGallery } from "./apex-gallery";

describe("canEnterApexGallery", () => {
  it("needs both a gallery-eligible category and a usable image", () => {
    expect(canEnterApexGallery({ is_gallery_eligible: true }, true)).toBe(true);
    expect(canEnterApexGallery({ is_gallery_eligible: true }, false)).toBe(false);
    expect(canEnterApexGallery({ is_gallery_eligible: false }, true)).toBe(false);
  });

  it("returns false when category is missing", () => {
    expect(canEnterApexGallery(null, true)).toBe(false);
    expect(canEnterApexGallery(undefined, true)).toBe(false);
  });
});
