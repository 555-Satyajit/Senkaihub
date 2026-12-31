import { describe, expect, it } from "vitest";
import {
  directoryHref,
  hasDirectoryFilters,
  parseDirectoryFilters,
  type DirectoryFilters,
} from "./directory-filters";

const parse = (query: string) => parseDirectoryFilters(new URLSearchParams(query));

describe("directory filters in the URL", () => {
  it("restores the same view from its own address", () => {
    const views: DirectoryFilters[] = [
      { q: "", focus: null, sort: "newest" },
      { q: "Tom & Jerry", focus: "watch_along", sort: "members" },
      { q: "影", focus: null, sort: "members" },
    ];
    for (const view of views) {
      expect(parse(directoryHref(view).split("?")[1] ?? "")).toEqual(view);
    }
  });

  it("leaves the defaults out of the address", () => {
    expect(directoryHref({ q: "  ", focus: null, sort: "newest" })).toBe("/clans");
    expect(directoryHref({ q: "", focus: "art", sort: "newest" })).toBe("/clans?focus=art");
  });

  it("ignores values it doesn't know", () => {
    expect(parse("focus=pirates&sort=rating")).toEqual({ q: "", focus: null, sort: "newest" });
  });

  it("knows when the list is narrowed; sorting alone isn't", () => {
    expect(hasDirectoryFilters(parse("sort=members"))).toBe(false);
    expect(hasDirectoryFilters(parse("q=shadow"))).toBe(true);
    expect(hasDirectoryFilters(parse("focus=art"))).toBe(true);
  });
});
