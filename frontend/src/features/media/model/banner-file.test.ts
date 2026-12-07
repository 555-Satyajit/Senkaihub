import { describe, expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import {
  BANNER_MAX_BYTES,
  BannerPrepareError,
  bannerCrop,
  bannerFileProblem,
  bannerUploadErrorMessage,
} from "./banner-file";
import { isUploadBusy, stateFromStatus, statusPollInterval } from "./banner-upload-state";
import type { UploadStatus } from "../api/media-api";

describe("bannerFileProblem", () => {
  it("accepts JPEG, PNG, and WebP under the size limit", () => {
    expect(bannerFileProblem({ type: "image/webp", size: 1000 })).toBeNull();
  });

  it("rejects other types and oversized files", () => {
    expect(bannerFileProblem({ type: "image/gif", size: 1000 })).toMatch(/JPEG, PNG, or WebP/);
    expect(bannerFileProblem({ type: "image/jpeg", size: BANNER_MAX_BYTES + 1 })).toMatch(/10 MB/);
  });
});

describe("bannerCrop", () => {
  it("center-crops a photo to 4:1 and shrinks it to 1600 wide", () => {
    expect(bannerCrop(3000, 2000)).toEqual({
      sx: 0, sy: 625, sw: 3000, sh: 750, width: 1600, height: 400,
    });
  });

  it("crops a very wide image from the middle without upscaling", () => {
    expect(bannerCrop(4000, 250)).toEqual({ sx: 1500, sy: 0, sw: 1000, sh: 250, width: 1000, height: 250 });
  });

  it("returns null for images too small to be a banner", () => {
    expect(bannerCrop(700, 700)).toBeNull();
    expect(bannerCrop(2000, 150)).toBeNull();
  });
});

describe("bannerUploadErrorMessage", () => {
  it("prefers our own messages, then the API's, then a generic one", () => {
    expect(bannerUploadErrorMessage(new BannerPrepareError("Too small"))).toBe("Too small");
    expect(
      bannerUploadErrorMessage(new ApiRequestError(429, { code: "too_many_uploads", message: "Slow down" })),
    ).toBe("Slow down");
    expect(bannerUploadErrorMessage(new TypeError("Failed to fetch"))).toMatch(/connection/);
  });
});

describe("upload state", () => {
  const status = (overrides: Partial<UploadStatus>): UploadStatus => ({
    id: "1", status: "processing", banner_url: null, error_code: null, error_message: null, ...overrides,
  });

  it("maps server status to what the user sees", () => {
    expect(stateFromStatus(undefined, false)).toEqual({ phase: "processing" });
    expect(stateFromStatus(status({ status: "ready", banner_url: "https://cdn/x.webp" }), false)).toEqual({
      phase: "ready", bannerUrl: "https://cdn/x.webp",
    });
    expect(stateFromStatus(status({ status: "failed", error_message: "Too small" }), false)).toEqual({
      phase: "failed", message: "Too small",
    });
    expect(stateFromStatus(undefined, true).phase).toBe("failed");
  });

  it("polls until a final state", () => {
    expect(statusPollInterval(undefined)).toBe(1000);
    expect(statusPollInterval(status({ status: "processing" }))).toBe(1000);
    expect(statusPollInterval(status({ status: "ready" }))).toBe(false);
  });

  it("is busy only while work is in flight", () => {
    expect(isUploadBusy({ phase: "uploading", progress: 0.5 })).toBe(true);
    expect(isUploadBusy({ phase: "ready", bannerUrl: "x" })).toBe(false);
  });
});
