import { describe, expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import { canSubmitPost, earlierVersionText, isEarlierVersion, needsImageAgain, submissionFor } from "./post-submission";

describe("submissionFor", () => {
  let n = 0;
  const newKey = () => `key-${++n}`;

  it("reuses the key when the same post is retried", () => {
    const first = submissionFor(null, "u1", newKey);
    expect(submissionFor(first, "u1", newKey)).toBe(first);
    const textOnly = submissionFor(null, null, newKey);
    expect(submissionFor(textOnly, null, newKey)).toBe(textOnly);
  });

  it("uses a new key for another image", () => {
    const first = submissionFor(null, "u1", newKey);
    expect(submissionFor(first, "u2", newKey).key).not.toBe(first.key);
    expect(submissionFor(first, null, newKey).key).not.toBe(first.key);
  });
});

describe("isEarlierVersion", () => {
  it("is true when the returned post isn't the one that was sent", () => {
    const sent = {
      title: "Dragon",
      caption: "ink, edited",
      provenance: "original",
      source_url: "",
      audience: "clan",
      clan_slug: "alpha",
      vault_id: 7,
      unlock_unit: 12,
    };
    expect(isEarlierVersion({ ...sent }, sent)).toBe(false);
    expect(isEarlierVersion({ ...sent, caption: "ink" }, sent)).toBe(true);
    expect(isEarlierVersion({ ...sent, title: "Drgon" }, sent)).toBe(true);
    expect(isEarlierVersion({ ...sent, provenance: "ai_generated" }, sent)).toBe(true);
    expect(isEarlierVersion({ ...sent, audience: "public" }, sent)).toBe(true);
    expect(isEarlierVersion({ ...sent, clan_slug: null }, sent)).toBe(true);
    expect(earlierVersionText({ ...sent, audience: "public" }, sent)).toContain("everyone can see it");
    expect(isEarlierVersion({ ...sent, vault_id: null }, sent)).toBe(true);
    expect(isEarlierVersion({ ...sent, unlock_unit: 3 }, sent)).toBe(true);
    expect(earlierVersionText({ ...sent, vault_id: null }, sent)).toContain("first sent it");
    expect(earlierVersionText({ ...sent, unlock_unit: 3 }, sent)).toContain("safe after 3");
    expect(earlierVersionText({ ...sent, caption: "ink" }, sent)).toContain("weren’t saved");
  });
});

describe("needsImageAgain", () => {
  it("is true only for an upload the server won't accept", () => {
    const error = (code: string) => new ApiRequestError(400, { code, message: "x" });
    expect(needsImageAgain(error("invalid_image_upload"))).toBe(true);
    expect(needsImageAgain(error("validation_error"))).toBe(false);
    expect(needsImageAgain(new TypeError("Failed to fetch"))).toBe(false);
  });
});

describe("canSubmitPost", () => {
  const post = { title: "Dragon", text: "ink", isOverLimit: false, upload: "idle" as const };

  it("needs a title and either text or an image", () => {
    expect(canSubmitPost(post)).toBe(true);
    expect(canSubmitPost({ ...post, title: " " })).toBe(false);
    expect(canSubmitPost({ ...post, text: "" })).toBe(false);
    expect(canSubmitPost({ ...post, text: "", upload: "ready" })).toBe(true);
    expect(canSubmitPost({ ...post, isOverLimit: true })).toBe(false);
  });

  it("waits for the image and never posts without a failed one", () => {
    for (const upload of ["uploading", "processing", "failed"] as const) {
      expect(canSubmitPost({ ...post, upload })).toBe(false);
    }
  });
});
