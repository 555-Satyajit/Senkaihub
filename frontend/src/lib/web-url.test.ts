import { describe, expect, it } from "vitest";
import { isWebUrl } from "./web-url";

describe("isWebUrl", () => {
  it("accepts full http and https links", () => {
    expect(isWebUrl("https://www.pixiv.net/artworks/1")).toBe(true);
    expect(isWebUrl("http://example.com")).toBe(true);
  });

  it("refuses other schemes, partial links and links the server would call too long", () => {
    for (const value of ["", "pixiv.net/artworks/1", "javascript:alert(1)", "data:text/html,x"]) {
      expect(isWebUrl(value)).toBe(false);
    }
    expect(isWebUrl(`https://example.com/${"a".repeat(500)}`)).toBe(false);
  });
});
