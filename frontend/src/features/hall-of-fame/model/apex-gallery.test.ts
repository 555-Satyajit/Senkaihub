import { describe, expect, it } from "vitest";
import type { PostItem } from "@/features/feed/model/feed-types";
import { apexTabHref, parseApexTab } from "./apex-tabs";
import type { ApexGalleryPage } from "./apex-types";
import { withShardResult } from "./gallery-cache";

const post = (id: string, likesCount: number): PostItem => ({
  id,
  author: { name: "Aki", username: "aki", avatar: "", clan: "", clanBadgeColor: "" },
  title: id,
  animeTitle: "Fan Art",
  category: "Fan Art",
  caption: "",
  hashtags: [],
  imageUrl: "https://media.test/a.webp",
  likesCount,
  isSharded: false,
  commentsCount: 0,
  clanPointsEarned: 0,
  timeAgo: "",
  viewsCount: "0",
});

const page = (...items: PostItem[]): ApexGalleryPage => ({ spotlight: null, items, nextCursor: null });

describe("apex tabs", () => {
  it("reads the tab from the URL and falls back to the gallery", () => {
    expect(parseApexTab("hall-of-fame")).toBe("hall-of-fame");
    expect(parseApexTab("gallery")).toBe("gallery");
    expect(parseApexTab("nope")).toBe("gallery");
    expect(parseApexTab(null)).toBe("gallery");
  });

  it("changes only the tab in the URL", () => {
    expect(apexTabHref("gallery")).toBe("/apex?tab=gallery");
    expect(apexTabHref("gallery", "tab=hall-of-fame&period=weekly&key=2026-W50")).toBe(
      "/apex?tab=gallery&period=weekly&key=2026-W50",
    );
  });
});

describe("withShardResult", () => {
  it("updates the post on whichever page it is, and nothing else", () => {
    const data = { pages: [page(post("a", 1)), page(post("b", 2), post("c", 3))], pageParams: [null, "x"] };
    const next = withShardResult(data, "b", { isSharded: true, likesCount: 9 });

    expect(next.pages[1].items[0]).toMatchObject({ id: "b", isSharded: true, likesCount: 9 });
    expect(next.pages[0].items[0]).toBe(data.pages[0].items[0]);
    expect(next.pages[1].items[1]).toBe(data.pages[1].items[1]);
    expect(next.pageParams).toBe(data.pageParams);
    expect(data.pages[1].items[0].likesCount).toBe(2);
  });

  it("keeps the same object when the post isn't cached", () => {
    const data = { pages: [page(post("a", 1))] };
    expect(withShardResult(data, "z", { isSharded: true, likesCount: 1 })).toBe(data);
  });
});
