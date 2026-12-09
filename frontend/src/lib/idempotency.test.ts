import { afterEach, describe, expect, it, vi } from "vitest";
import { newIdempotencyKey } from "./idempotency";

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

describe("newIdempotencyKey", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("returns a UUID v4", () => {
    expect(newIdempotencyKey()).toMatch(UUID_V4);
  });

  it("falls back to a valid UUID v4 without crypto.randomUUID", () => {
    const realCrypto = globalThis.crypto;
    vi.stubGlobal("crypto", {
      getRandomValues: (arr: Uint8Array) => realCrypto.getRandomValues(arr),
    });
    const key = newIdempotencyKey();
    expect(key).toMatch(UUID_V4);
  });

  it("returns a different key each call", () => {
    expect(newIdempotencyKey()).not.toBe(newIdempotencyKey());
  });
});
