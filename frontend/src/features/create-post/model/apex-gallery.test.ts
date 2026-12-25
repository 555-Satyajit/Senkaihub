import { describe, expect, it } from "vitest";
import { canEnterApexGallery } from "./apex-gallery";

describe("canEnterApexGallery", () => {
  it("needs both a gallery-eligible category and a usable image", () => {
    expect(canEnterApexGallery({ is_gallery_eligible: true }, true, "original")).toBe(true);
    expect(canEnterApexGallery({ is_gallery_eligible: true }, false, "original")).toBe(false);
    expect(canEnterApexGallery({ is_gallery_eligible: false }, true, "original")).toBe(false);
  });

  it("returns false when category is missing", () => {
    expect(canEnterApexGallery(null, true, "original")).toBe(false);
    expect(canEnterApexGallery(undefined, true, "original")).toBe(false);
  });

  it("keeps reposts out, and lets labelled AI work in", () => {
    expect(canEnterApexGallery({ is_gallery_eligible: true }, true, "repost")).toBe(false);
    expect(canEnterApexGallery({ is_gallery_eligible: true }, true, "ai_generated")).toBe(true);
  });
});
