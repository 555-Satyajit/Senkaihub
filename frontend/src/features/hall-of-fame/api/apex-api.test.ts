import { afterEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import {
  fetchApexGallery,
  fetchGalleryCategories,
  fetchHallOfFame,
  fetchHofPeriods,
} from "./apex-api";
import type { ApiApexGallery, ApiHallOfFameEntry, ApiPostCategory } from "./apex-mappers";

const fanArt: ApiPostCategory = { id: 1, name: "Fan Art", slug: "fan-art", is_gallery_eligible: true, is_ai_category: false, is_war_eligible: false };
const review: ApiPostCategory = { id: 2, name: "Review", slug: "review", is_gallery_eligible: false, is_ai_category: false, is_war_eligible: false };

const post: ApiApexGallery["items"][number] = {
  public_id: "p1",
  author: { username: "aki", display_name: "Aki", avatar_url: "https://media.test/aki.webp" },
  title: "Dragon",
  caption: "ink",
  category: fanArt,
  clan: null,
  audience: "public",
  image_url: "https://media.test/p1.webp",
  thumbnail_url: "https://media.test/p1_thumb.webp",
  blur_data_url: "",
  is_spoiler: false,
  include_in_gallery: true,
  is_apex_gallery: true,
  is_boosted: false,
  apex_champion: { count: 2, best_rank: 1, latest_period_type: "weekly", latest_period_key: "2026-W50" },
  provenance: "original",
  source_url: "",
  is_verified_oc: false,
  spoiler_threshold: "",
  poll_duration: "",
  poll_options: [],
  likes_count: 7,
  comments_count: 3,
  views_count: 40,
  is_sharded: true,
  is_bookmarked: false,
  user_vote_option_id: null,
  created_at: "2026-12-10T00:00:00Z",
};

const entry: ApiHallOfFameEntry = {
  rank: 1,
  score: 21,
  shards: 5,
  comments: 3,
  post,
  snapshot: {
    post_public_id: "p1",
    title: "Dragon",
    thumbnail_url: "t",
    image_url: "i",
    blur_data_url: "b",
    is_spoiler: true,
    category_slug: "fan-art",
    category_name: "Fan Art",
    author_username: "aki",
    author_display_name: "Aki",
    author_avatar_url: "a",
  },
  post_removed: false,
  private_creator: false,
  awarded_at: "2026-12-14T00:15:00Z",
};

/** Answer the next request with `body` and return the URL it was sent to. */
function respond(body: unknown, status = 200) {
  const seen: { url?: URL; credentials?: RequestCredentials } = {};
  const original = apiClient.GET;
  vi.spyOn(apiClient, "GET").mockImplementation(((path: never, init: object) =>
    original(path, {
      ...init,
      fetch: async (request: Request) => {
        seen.url = new URL(request.url);
        seen.credentials = request.credentials;
        return Response.json(body, { status });
      },
    } as never)) as unknown as typeof apiClient.GET);
  return seen;
}

afterEach(() => vi.restoreAllMocks());

describe("fetchApexGallery", () => {
  it("asks for the trending lane of every category by default and maps posts like the feed", async () => {
    const spotlight = { week_key: "2026-W50", category: fanArt, headline: "Fan Art week" };
    const sent = respond({ spotlight, items: [post], next_cursor: "c2" });

    const page = await fetchApexGallery();

    expect(sent.url?.pathname).toBe("/api/posts/apex/gallery");
    expect(Object.fromEntries(sent.url!.searchParams)).toEqual({
      category: "all",
      lane: "trending",
      limit: "20",
    });
    expect(sent.credentials).toBe("include");
    expect(page.spotlight).toEqual({
      weekKey: "2026-W50",
      category: { slug: "fan-art", name: "Fan Art" },
      headline: "Fan Art week",
    });
    expect(page.nextCursor).toBe("c2");
    expect(page.items[0]).toMatchObject({
      id: "p1",
      likesCount: 7,
      isSharded: true,
      isApexGallery: true,
      apexChampion: { count: 2, bestRank: 1 },
    });
  });

  it("passes the category, lane and cursor, and maps a last page without a spotlight", async () => {
    const sent = respond({ items: [] });
    const page = await fetchApexGallery({ category: "fan-art", lane: "top", cursor: "c2", limit: 5 });
    expect(Object.fromEntries(sent.url!.searchParams)).toEqual({
      category: "fan-art",
      lane: "top",
      cursor: "c2",
      limit: "5",
    });
    expect(page).toEqual({ spotlight: null, items: [], nextCursor: null });
  });
});

describe("fetchHallOfFame", () => {
  it("maps entries with their live post and snapshot", async () => {
    const sent = respond({ period_type: "weekly", period_key: "2026-W50", scope: "all", entries: [entry] });
    const page = await fetchHallOfFame();
    expect(Object.fromEntries(sent.url!.searchParams)).toEqual({ period_type: "weekly", scope: "all" });
    expect(page).toMatchObject({ periodType: "weekly", periodKey: "2026-W50", scope: "all" });
    expect(page.entries[0]).toEqual({
      rank: 1,
      score: 21,
      shards: 5,
      comments: 3,
      post: expect.objectContaining({ id: "p1", title: "Dragon" }),
      snapshot: {
        postPublicId: "p1",
        title: "Dragon",
        thumbnailUrl: "t",
        imageUrl: "i",
        blurDataUrl: "b",
        isSpoiler: true,
        categorySlug: "fan-art",
        categoryName: "Fan Art",
        authorUsername: "aki",
        authorDisplayName: "Aki",
        authorAvatarUrl: "a",
      },
      postRemoved: false,
      privateCreator: false,
      awardedAt: "2026-12-14T00:15:00Z",
    });
  });

  it("marks a live spoiler that has no threshold", async () => {
    const spoiler = { ...entry, post: { ...post, is_spoiler: true, spoiler_threshold: "" } };
    respond({ period_type: "weekly", period_key: "2026-W50", scope: "all", entries: [spoiler] });
    expect((await fetchHallOfFame()).entries[0].post?.spoilerSafeFor).toBe("Spoiler");
  });

  it("keeps the snapshot when the post is gone", async () => {
    const removed = { ...entry, post: null, post_removed: true };
    respond({ period_type: "yearly", period_key: "2025", scope: "fan-art", entries: [removed] });
    const page = await fetchHallOfFame({ periodType: "yearly", periodKey: "2025", scope: "fan-art" });
    expect(page.entries[0]).toMatchObject({ post: null, postRemoved: true, snapshot: { title: "Dragon" } });
  });

  it("throws the API's own code and message", async () => {
    respond({ code: "period_not_closed", message: "Period not closed yet." }, 404);
    const failure = await fetchHallOfFame({ periodKey: "2099-W01" }).catch((e: unknown) => e);
    expect(failure).toBeInstanceOf(ApiRequestError);
    expect(failure).toMatchObject({
      status: 404,
      message: "Period not closed yet.",
      body: { code: "period_not_closed" },
    });
  });
});

it("fetchHofPeriods maps the archive page", async () => {
  const sent = respond({ items: [{ period_key: "2026-12", entry_count: 10 }], next_cursor: "n" });
  expect(await fetchHofPeriods({ periodType: "monthly", scope: "fan-art" })).toEqual({
    items: [{ periodKey: "2026-12", entryCount: 10 }],
    nextCursor: "n",
  });
  expect(sent.url?.pathname).toBe("/api/posts/apex/hall-of-fame/periods");
});

it("fetchGalleryCategories keeps only gallery-eligible categories", async () => {
  respond([fanArt, review]);
  expect(await fetchGalleryCategories()).toEqual([{ slug: "fan-art", name: "Fan Art" }]);
});
