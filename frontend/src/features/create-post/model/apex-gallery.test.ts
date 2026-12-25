import { describe, expect, it } from "vitest";
import { canEnterApexGallery, needsAiCategory } from "./apex-gallery";

const art = { is_gallery_eligible: true, is_ai_category: false };
const aiArt = { is_gallery_eligible: true, is_ai_category: true };

describe("canEnterApexGallery", () => {
  it("needs both a gallery-eligible category and a usable image", () => {
    expect(canEnterApexGallery({ is_gallery_eligible: true, is_ai_category: false }, true, "original")).toBe(true);
    expect(canEnterApexGallery({ is_gallery_eligible: true, is_ai_category: false }, false, "original")).toBe(false);
    expect(canEnterApexGallery({ is_gallery_eligible: false, is_ai_category: false }, true, "original")).toBe(false);
  });

  it("returns false when category is missing", () => {
    expect(canEnterApexGallery(null, true, "original")).toBe(false);
    expect(canEnterApexGallery(undefined, true, "original")).toBe(false);
  });

  it("keeps reposts out, and AI work out of categories that aren't for AI", () => {
    expect(canEnterApexGallery(art, true, "repost")).toBe(false);
    expect(canEnterApexGallery(aiArt, true, "repost")).toBe(false);
    expect(canEnterApexGallery(art, true, "ai_generated")).toBe(false);
    expect(canEnterApexGallery(art, true, "ai_assisted")).toBe(false);
    expect(canEnterApexGallery(aiArt, true, "ai_generated")).toBe(true);
  });
});

describe("needsAiCategory", () => {
  it("is true only when an AI category is all that's missing", () => {
    expect(needsAiCategory(art, true, "ai_generated")).toBe(true);
    expect(needsAiCategory(aiArt, true, "ai_generated")).toBe(false);
    expect(needsAiCategory(art, false, "ai_generated")).toBe(false);
    expect(needsAiCategory({ ...art, is_gallery_eligible: false }, true, "ai_generated")).toBe(false);
    expect(needsAiCategory(art, true, "original")).toBe(false);
    expect(needsAiCategory(art, true, "repost")).toBe(false);
  });
});
