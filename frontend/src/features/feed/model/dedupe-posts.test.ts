import { describe, expect, it } from "vitest";
import { dedupePosts } from "./dedupe-posts";
import type { PostItem } from "./feed-types";

function makePost(id: string, overrides: Partial<PostItem> = {}): PostItem {
  return {
    id,
    author: {
      name: "Artist",
      username: "artist",
      avatar: "",
      clan: "Public Feed",
      clanBadgeColor: "hsl(var(--primary))",
    },
    animeTitle: "Fan Art",
    category: "Fan Art",
    caption: "caption",
    hashtags: [],
    imageUrl: "https://media.example.com/art.webp",
    likesCount: 0,
    commentsCount: 0,
    clanPointsEarned: 0,
    timeAgo: "today",
    viewsCount: "0",
    ...overrides,
  };
}

describe("dedupePosts", () => {
  it("drops duplicate ids while keeping the first occurrence", () => {
    const boosted = makePost("post-1", { isBoosted: true, isApexGallery: true });
    const organic = makePost("post-2");
    const organicRepeat = makePost("post-1", { isBoosted: false, isApexGallery: true });

    const result = dedupePosts([boosted, organic, organicRepeat]);
    expect(result.map((p) => p.id)).toEqual(["post-1", "post-2"]);
    expect(result[0].isBoosted).toBe(true);
  });

  it("handles duplicates within the first page as well", () => {
    const a = makePost("a");
    const dupA = makePost("a");
    const b = makePost("b");

    expect(dedupePosts([a, dupA, b]).map((p) => p.id)).toEqual(["a", "b"]);
  });
});
