import { describe, expect, it } from "vitest";
import { canEnterApexGallery } from "./apex-gallery";

describe("canEnterApexGallery", () => {
  it("returns true when category is gallery-eligible and an image is attached", () => {
    expect(
      canEnterApexGallery({ is_gallery_eligible: true }, "data:image/png;base64,abc")
    ).toBe(true);
    expect(
      canEnterApexGallery({ is_gallery_eligible: true }, "https://cdn.example.com/art.webp")
    ).toBe(true);
  });

  it("returns false when category is not gallery-eligible", () => {
    expect(
      canEnterApexGallery({ is_gallery_eligible: false }, "https://cdn.example.com/art.webp")
    ).toBe(false);
  });

  it("returns false when category is missing", () => {
    expect(canEnterApexGallery(null, "https://cdn.example.com/art.webp")).toBe(false);
    expect(canEnterApexGallery(undefined, "https://cdn.example.com/art.webp")).toBe(false);
  });

  it("returns false when no image is attached or imageUrl is blank", () => {
    expect(canEnterApexGallery({ is_gallery_eligible: true }, "")).toBe(false);
    expect(canEnterApexGallery({ is_gallery_eligible: true }, "   ")).toBe(false);
    expect(canEnterApexGallery({ is_gallery_eligible: true }, null)).toBe(false);
    expect(canEnterApexGallery({ is_gallery_eligible: true }, undefined)).toBe(false);
  });
});
