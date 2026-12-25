import { describe, expect, it } from "vitest";
import type { PostItem } from "@/features/feed";
import type { HallOfFameEntry } from "./apex-types";
import { hofCard, splitPodium, withHofShardResult } from "./hof-entry";

const post = {
  id: "p1",
  title: "Live",
  imageUrl: "full.webp",
  thumbnailUrl: "thumb.webp",
  author: { name: "Aki", username: "aki", avatar: "a.webp" },
  likesCount: 5,
} as PostItem;

const entry = (rank: number, overrides: Partial<HallOfFameEntry> = {}): HallOfFameEntry => ({
  rank,
  score: 1,
  shards: 1,
  comments: 0,
  post: null,
  snapshot: {
    postPublicId: "p1",
    title: "Snapshot",
    thumbnailUrl: "",
    imageUrl: "old.webp",
    blurDataUrl: "",
    isSpoiler: false,
    categorySlug: "art",
    categoryName: "Art",
    authorUsername: "aki",
    authorDisplayName: "Aki",
    authorAvatarUrl: "a.webp",
  },
  postRemoved: false,
  privateCreator: false,
  awardedAt: "2026-12-14T00:15:00Z",
  ...overrides,
});

describe("hofCard", () => {
  it("links a live post and its author", () => {
    expect(hofCard(entry(1, { post }))).toMatchObject({
      title: "Live",
      imageUrl: "thumb.webp",
      postHref: "/post/p1",
      authorHref: "/profile/aki",
    });
  });

  it("shows a removed post from its snapshot, without links", () => {
    expect(hofCard(entry(1, { postRemoved: true }))).toMatchObject({
      title: "Snapshot",
      imageUrl: "old.webp",
      authorName: "Aki",
      postHref: null,
      authorHref: null,
    });
  });

  it("keeps a spoiler blurred with and without its post", () => {
    const base = entry(1);
    const spoiler = { ...base.snapshot, isSpoiler: true };
    expect(hofCard(entry(1, { post: { ...post, spoilerSafeFor: "Episode 6" } })).spoiler).toBe("Spoiler: Episode 6");
    expect(hofCard(entry(1, { post })).spoiler).toBeNull();
    expect(hofCard(entry(1, { postRemoved: true, snapshot: spoiler })).spoiler).toBe("Spoiler");
    expect(hofCard(entry(1, { privateCreator: true, snapshot: spoiler })).spoiler).toBe("Spoiler");
    expect(hofCard(base).spoiler).toBeNull();
  });

  it("never names a private creator", () => {
    expect(hofCard(entry(1, { privateCreator: true }))).toMatchObject({
      authorName: "Private creator",
      authorAvatar: "",
      authorHref: null,
    });
  });
});

describe("splitPodium", () => {
  it("keeps the ranks when one is missing", () => {
    const { podium, rest } = splitPodium([entry(5), entry(3), entry(1)]);
    expect(podium.map(({ rank }) => rank)).toEqual([1, 3]);
    expect(rest.map(({ rank }) => rank)).toEqual([5]);
  });
});

describe("withHofShardResult", () => {
  const page = {
    periodType: "weekly" as const,
    periodKey: "2026-W50",
    scope: "all",
    entries: [entry(1, { post }), entry(2)],
  };

  it("updates only the sharded post", () => {
    const updated = withHofShardResult(page, "p1", { isSharded: true, likesCount: 6 });
    expect(updated.entries[0].post).toMatchObject({ isSharded: true, likesCount: 6 });
    expect(updated.entries[1]).toBe(page.entries[1]);
    expect(withHofShardResult(page, "other", { isSharded: true, likesCount: 6 })).toBe(page);
  });
});
