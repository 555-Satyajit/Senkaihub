import { describe, expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import type { ClanUploadStatus, PostUploadStatus } from "../api/media-api";
import { IMAGE_MAX_BYTES, imageFileProblem, uploadErrorMessage } from "./image-file";
import {
  isPostUploadBusy,
  postStatusPollInterval,
  stateFromClanStatus,
  stateFromPostStatus,
} from "./post-upload-state";

const status = (overrides: Partial<PostUploadStatus>): PostUploadStatus => ({
  id: "u1", status: "processing", image_url: null, thumbnail_url: null, blur_data_url: null,
  ai_metadata_detected: false, error_code: null, error_message: null, ...overrides,
});

describe("stateFromPostStatus", () => {
  it("stays processing until the server has a result", () => {
    expect(stateFromPostStatus(undefined, false)).toEqual({ phase: "processing" });
    expect(stateFromPostStatus(status({ status: "pending" }), false)).toEqual({ phase: "processing" });
    expect(stateFromPostStatus(status({}), false)).toEqual({ phase: "processing" });
  });

  it("gives the upload's id and URLs once ready", () => {
    const ready = status({
      status: "ready", image_url: "https://cdn/a.webp", thumbnail_url: "https://cdn/a_thumb.webp",
      blur_data_url: "data:image/webp;base64,x",
    });
    expect(stateFromPostStatus(ready, false)).toEqual({
      phase: "ready", uploadId: "u1", imageUrl: "https://cdn/a.webp",
      thumbnailUrl: "https://cdn/a_thumb.webp", blurDataUrl: "data:image/webp;base64,x",
      aiMetadataDetected: false,
    });
    expect(stateFromPostStatus({ ...ready, ai_metadata_detected: true }, false)).toMatchObject({
      aiMetadataDetected: true,
    });
    // A later check that fails doesn't undo it.
    expect(stateFromPostStatus(ready, true)).toMatchObject({ phase: "ready", uploadId: "u1" });
  });

  it("shows the server's message, and offers a retry only when one could work", () => {
    const failed = (error_code: string, error_message: string) =>
      stateFromPostStatus(status({ status: "failed", error_code, error_message }), false);

    expect(failed("nsfw_rejected", "This image isn't allowed on SenkaiHub.")).toEqual({
      phase: "failed", message: "This image isn't allowed on SenkaiHub.", canRetry: false,
    });
    expect(failed("scan_unavailable", "We couldn't check this image. Try again.")).toEqual({
      phase: "failed", message: "We couldn't check this image. Try again.", canRetry: true,
    });
  });

  it("fails with a retry when the status can't be read or the upload was discarded", () => {
    expect(stateFromPostStatus(undefined, true)).toMatchObject({ phase: "failed", canRetry: true });
    expect(stateFromPostStatus(status({}), true)).toMatchObject({ phase: "failed", canRetry: true });
    expect(stateFromPostStatus(status({ status: "discarded" }), false)).toMatchObject({
      phase: "failed", canRetry: true,
    });
  });
});

describe("stateFromClanStatus", () => {
  const clanStatus = (overrides: Partial<ClanUploadStatus>): ClanUploadStatus => ({
    id: "c1", status: "processing", image_url: null, error_code: null, error_message: null, ...overrides,
  });

  it("gives the id to send with the clan once the image is ready", () => {
    expect(
      stateFromClanStatus(clanStatus({ status: "ready", image_url: "https://cdn/crest.webp" }), false),
    ).toEqual({ phase: "ready", uploadId: "c1", imageUrl: "https://cdn/crest.webp" });
  });

  it("waits, fails and offers a retry like a post image", () => {
    expect(stateFromClanStatus(clanStatus({}), false)).toEqual({ phase: "processing" });
    expect(stateFromClanStatus(undefined, true)).toMatchObject({ phase: "failed", canRetry: true });
    const small = clanStatus({
      status: "failed", error_code: "image_too_small", error_message: "Use a crest of at least 256×256.",
    });
    expect(stateFromClanStatus(small, false)).toEqual({
      phase: "failed", message: "Use a crest of at least 256×256.", canRetry: false,
    });
  });
});

describe("postStatusPollInterval", () => {
  it("backs off from 1s to 5s, then stops at a final state", () => {
    expect(postStatusPollInterval(undefined, 0)).toBe(1000);
    expect(postStatusPollInterval(status({}), 1)).toBe(1000);
    expect(postStatusPollInterval(status({}), 2)).toBe(1500);
    expect(postStatusPollInterval(status({}), 20)).toBe(5000);
    expect(postStatusPollInterval(status({ status: "ready" }), 3)).toBe(false);
    expect(postStatusPollInterval(status({ status: "failed" }), 3)).toBe(false);
  });
});

describe("isPostUploadBusy", () => {
  it("is busy only while work is in flight", () => {
    expect(isPostUploadBusy({ phase: "uploading", progress: 0.2 })).toBe(true);
    expect(isPostUploadBusy({ phase: "processing" })).toBe(true);
    expect(isPostUploadBusy({ phase: "idle" })).toBe(false);
    expect(isPostUploadBusy({ phase: "failed", message: "x", canRetry: true })).toBe(false);
  });
});

describe("image files", () => {
  it("accepts JPEG, PNG and WebP up to 10 MB", () => {
    expect(imageFileProblem({ type: "image/png", size: IMAGE_MAX_BYTES })).toBeNull();
    expect(imageFileProblem({ type: "image/gif", size: 10 })).toMatch(/JPEG, PNG, or WebP/);
    expect(imageFileProblem({ type: "", size: 10 })).toMatch(/JPEG, PNG, or WebP/);
    expect(imageFileProblem({ type: "image/png", size: IMAGE_MAX_BYTES + 1 })).toMatch(/10 MB/);
  });

  it("prefers the API's message", () => {
    const body = { code: "too_many_uploads", message: "Slow down" };
    expect(uploadErrorMessage(new ApiRequestError(429, body))).toBe("Slow down");
    expect(uploadErrorMessage(new TypeError("Failed to fetch"))).toMatch(/connection/);
  });
});
