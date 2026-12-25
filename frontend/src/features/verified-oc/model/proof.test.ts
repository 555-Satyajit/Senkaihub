import { describe, expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import type { ProofUploadState } from "@/features/media";
import {
  canVerifyPost,
  isAlreadyDecided,
  proofErrorMessage,
  proofImagesProblem,
  toProofPayload,
} from "./proof";

const ready = (uploadId: string): ProofUploadState => ({ phase: "ready", uploadId });
const failed: ProofUploadState = { phase: "failed", message: "x", canRetry: true };

describe("canVerifyPost", () => {
  const post = {
    author: { username: "aki" }, provenance: "original", imageUrl: "https://cdn/a.webp", isVerifiedOc: false,
  };

  it("is for the author of an original image post", () => {
    expect(canVerifyPost("aki", post)).toBe(true);
    expect(canVerifyPost("ren", post)).toBe(false);
    expect(canVerifyPost(undefined, post)).toBe(false);
  });

  it("is not for reposts, AI work, text posts or verified posts", () => {
    expect(canVerifyPost("aki", { ...post, provenance: "repost" })).toBe(false);
    expect(canVerifyPost("aki", { ...post, provenance: "ai_assisted" })).toBe(false);
    expect(canVerifyPost("aki", { ...post, imageUrl: "" })).toBe(false);
    expect(canVerifyPost("aki", { ...post, isVerifiedOc: true })).toBe(false);
  });
});

describe("proofImagesProblem", () => {
  it("needs at least one image, and all of them ready", () => {
    expect(proofImagesProblem([])).toMatch(/at least one/);
    expect(proofImagesProblem([ready("a"), { phase: "processing" }])).toMatch(/Wait/);
    expect(proofImagesProblem([ready("a"), failed])).toMatch(/remove/);
    expect(proofImagesProblem([ready("a"), ready("b")])).toBeNull();
  });
});

describe("toProofPayload", () => {
  it("sends the upload ids and a trimmed note", () => {
    expect(toProofPayload([ready("a"), ready("b")], " layers ")).toEqual({
      upload_ids: ["a", "b"], note: "layers",
    });
  });
});

describe("proof errors", () => {
  const error = (code: string) => new ApiRequestError(409, { code, message: "Server says" });

  it("spots a proof that was already sent or approved", () => {
    expect(isAlreadyDecided(error("proof_pending"))).toBe(true);
    expect(isAlreadyDecided(error("proof_approved"))).toBe(true);
    expect(isAlreadyDecided(error("invalid_proof_upload"))).toBe(false);
    expect(isAlreadyDecided(new TypeError("Failed to fetch"))).toBe(false);
  });

  it("prefers the API's message", () => {
    expect(proofErrorMessage(error("invalid_proof_upload"))).toBe("Server says");
    expect(proofErrorMessage(new TypeError("Failed to fetch"))).toMatch(/connection/);
  });
});
