import { afterEach, describe, expect, it, vi } from "vitest";
import { votePostPoll } from "./feed-api";

vi.mock("@/lib/api/client", () => ({
  API_BASE_URL: "http://localhost:8000",
  csrfHeaders: async () => ({ "X-CSRFToken": "test" }),
}));

describe("votePostPoll error handling", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("surfaces backend message when a poll has closed (409)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json(
          { code: "conflict", message: "This poll has closed." },
          { status: 409 },
        ),
      ),
    );

    await expect(votePostPoll("post-3", 2)).rejects.toThrow("This poll has closed.");
  });

  it("falls back to detail or default text", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(Response.json({ detail: "Poll unavailable" }, { status: 404 })),
    );
    await expect(votePostPoll("post-3", 2)).rejects.toThrow("Poll unavailable");

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("err", { status: 500 })));
    await expect(votePostPoll("post-3", 2)).rejects.toThrow("Failed to vote");
  });
});
