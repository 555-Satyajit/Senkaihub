import { describe, expect, it } from "vitest";
import {
  EMPTY_PROVENANCE,
  provenanceOf,
  provenancePayload,
  sourceUrlProblem,
} from "./provenance";

describe("provenanceOf", () => {
  it("starts as original, and as AI-generated only when the file says so", () => {
    expect(provenanceOf(EMPTY_PROVENANCE, false)).toBe("original");
    expect(provenanceOf(EMPTY_PROVENANCE, true)).toBe("ai_generated");
  });

  it("keeps a manual choice whatever the file says", () => {
    expect(provenanceOf({ choice: "original", sourceUrl: "" }, true)).toBe("original");
    expect(provenanceOf({ choice: "ai_assisted", sourceUrl: "" }, true)).toBe("ai_assisted");
    expect(provenanceOf({ choice: "repost", sourceUrl: "" }, false)).toBe("repost");
  });
});

describe("sourceUrlProblem", () => {
  it("needs a full web link for a repost", () => {
    expect(sourceUrlProblem("repost", "  ")).toMatch(/Add a link/);
    expect(sourceUrlProblem("repost", "pixiv.net/1")).toMatch(/https/);
    expect(sourceUrlProblem("repost", "javascript:alert(1)")).toMatch(/https/);
    expect(sourceUrlProblem("repost", " https://pixiv.net/1 ")).toBeNull();
  });

  it("ignores the link for anything else", () => {
    expect(sourceUrlProblem("original", "")).toBeNull();
    expect(sourceUrlProblem("ai_generated", "nonsense")).toBeNull();
  });
});

describe("provenancePayload", () => {
  it("sends the link only with a repost", () => {
    expect(provenancePayload("repost", " https://pixiv.net/1 ")).toEqual({
      provenance: "repost",
      source_url: "https://pixiv.net/1",
    });
    expect(provenancePayload("original", "https://pixiv.net/1")).toEqual({
      provenance: "original",
      source_url: "",
    });
  });
});
