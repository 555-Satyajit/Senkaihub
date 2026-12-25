import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import { createPost, type CreatePostPayload } from "./create-post-api";

vi.mock("@/lib/api/client", () => ({
  API_BASE_URL: "https://api.test",
  csrfHeaders: async () => ({ "X-CSRFToken": "token" }),
}));

const payload: CreatePostPayload = {
  title: "Dragon",
  caption: "ink",
  category_slug: "fan-art",
  image_upload_id: "u1",
  is_spoiler: false,
  include_in_gallery: true,
  spoiler_threshold: "",
};

const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  fetchMock.mockReset();
});

describe("createPost", () => {
  it("sends the upload id, the gallery opt-in and the idempotency key", async () => {
    fetchMock.mockResolvedValue(Response.json({ public_id: "p1" }, { status: 201 }));

    await createPost(payload, "key-1");

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("https://api.test/api/posts/");
    expect(JSON.parse(String(init?.body))).toEqual(payload);
    expect(init?.headers).toMatchObject({ "Idempotency-Key": "key-1", "X-CSRFToken": "token" });
  });

  it("surfaces the server's message when the gallery opt-in is rejected", async () => {
    const body = {
      code: "gallery_not_eligible",
      message: "Only image posts in Apex Gallery categories can enter the gallery.",
      fields: null,
    };
    fetchMock.mockResolvedValue(Response.json(body, { status: 422 }));

    const failure = await createPost(payload).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiRequestError);
    expect(failure).toMatchObject({ status: 422, message: body.message, body });
  });

  it("keeps the status when the error response is not JSON", async () => {
    fetchMock.mockResolvedValue(new Response("<html>Bad gateway</html>", { status: 502 }));

    await expect(createPost(payload)).rejects.toMatchObject({ status: 502, body: null });
  });
});
