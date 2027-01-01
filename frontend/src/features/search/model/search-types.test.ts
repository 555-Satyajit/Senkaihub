import { describe, expect, it } from "vitest";
import {
  addRecentSearch,
  parseSearchTab,
  removeRecentSearch,
  searchHref,
} from "./search-types";

describe("search-types", () => {
  it("parses known tabs and falls back to all", () => {
    expect(parseSearchTab("clans")).toBe("clans");
    expect(parseSearchTab("series")).toBe("series");
    expect(parseSearchTab("unknown")).toBe("all");
    expect(parseSearchTab(null)).toBe("all");
  });

  it("builds search URLs cleanly", () => {
    expect(searchHref()).toBe("/search");
    expect(searchHref(" naruto ")).toBe("/search?q=naruto");
    expect(searchHref("naruto", "clans")).toBe("/search?q=naruto&tab=clans");
    expect(searchHref("", "series")).toBe("/search?tab=series");
  });

  it("deduplicates and caps recent searches", () => {
    const first = addRecentSearch(["Naruto", "Frieren"], "naruto");
    expect(first).toEqual(["naruto", "Frieren"]);
    expect(removeRecentSearch(first, "Frieren")).toEqual(["naruto"]);
    const filled = Array.from({ length: 10 }, (_, i) => `item-${i}`).reduce(
      (acc, term) => addRecentSearch(acc, term),
      [] as string[],
    );
    expect(filled).toHaveLength(8);
    expect(filled[0]).toBe("item-9");
  });
});
