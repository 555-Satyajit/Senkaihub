import { afterEach, describe, expect, it, vi } from "vitest";
import { createPostComment, deletePostComment, updatePostComment } from "./comment-api";

vi.mock("@/lib/api/client", () => ({
  API_BASE_URL: "http://localhost:8000",
  csrfHeaders: async () => ({ "X-CSRFToken": "test" }),
}));

describe("comment-api error parsing", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("surfaces backend message envelope on 429 duplicate comment", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json(
          {
            code: "rate_limited",
            message: "Duplicate comment detected. Please wait before posting the same comment again.",
          },
          { status: 429 },
        ),
      ),
    );

    await expect(createPostComment("post-1", "hii", null, "idem-1")).rejects.toThrow(
      "Duplicate comment detected. Please wait before posting the same comment again.",
    );
  });

  it("falls back to detail when message is absent", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(Response.json({ detail: "Not allowed" }, { status: 403 })),
    );

    await expect(updatePostComment(42, "edited")).rejects.toThrow("Not allowed");
  });

  it("falls back to status text for non-JSON errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("oops", { status: 500 })),
    );

    await expect(deletePostComment(42)).rejects.toThrow("Failed to delete comment (500)");
  });
});
