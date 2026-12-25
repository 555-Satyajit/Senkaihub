import { describe, expect, it, vi } from "vitest";
import type { ProofUploadStatus } from "../api/media-api";
import { waitForProof } from "./proof-upload";

const status = (overrides: Partial<ProofUploadStatus>): ProofUploadStatus => ({
  id: "u1", status: "processing", error_code: null, error_message: null, ...overrides,
});
const wait = () => Promise.resolve();

describe("waitForProof", () => {
  it("checks until the image is ready", async () => {
    const check = vi
      .fn<() => Promise<ProofUploadStatus>>()
      .mockResolvedValueOnce(status({}))
      .mockResolvedValueOnce(status({ status: "ready" }));
    expect(await waitForProof("u1", check, wait)).toEqual({ phase: "ready", uploadId: "u1" });
    expect(check).toHaveBeenCalledTimes(2);
  });

  it("stops at the server's failure, with a retry only when one could work", async () => {
    const failed = (error_code: string) => () =>
      Promise.resolve(status({ status: "failed", error_code, error_message: "No" }));
    expect(await waitForProof("u1", failed("invalid_image"), wait)).toEqual({
      phase: "failed", message: "No", canRetry: false,
    });
    expect(await waitForProof("u1", failed("timed_out"), wait)).toMatchObject({ canRetry: true });
  });

  it("puts up with two failed checks in a row, not three", async () => {
    const offline = () => Promise.reject(new TypeError("Failed to fetch"));
    const recovers = vi
      .fn<() => Promise<ProofUploadStatus>>()
      .mockImplementationOnce(offline)
      .mockImplementationOnce(offline)
      .mockResolvedValue(status({ status: "ready" }));
    expect(await waitForProof("u1", recovers, wait)).toMatchObject({ phase: "ready" });
    expect(await waitForProof("u1", offline, wait)).toMatchObject({ phase: "failed", canRetry: true });
  });

  it("ends when the wait is cancelled", async () => {
    const cancelled = () => Promise.reject(new Error("cancelled"));
    await expect(waitForProof("u1", async () => status({}), cancelled)).rejects.toThrow("cancelled");
  });
});
