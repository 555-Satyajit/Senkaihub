import { describe, expect, it } from "vitest";
import { removalText, withoutPinned } from "./clan-feed";

describe("withoutPinned", () => {
  const posts = [{ id: "a" }, { id: "b" }, { id: "c" }];

  it("doesn't repeat pinned posts below", () => {
    expect(withoutPinned(posts, [{ id: "b" }])).toEqual([{ id: "a" }, { id: "c" }]);
  });

  it("puts a post back in its place once it is unpinned", () => {
    expect(withoutPinned(posts, [])).toEqual(posts);
  });

  it("copes with a pinned post that hasn't been loaded below", () => {
    expect(withoutPinned(posts, [{ id: "old" }])).toEqual(posts);
  });
});

describe("removalText", () => {
  const author = { username: "aki" };

  it("says who can still see the post", () => {
    expect(removalText({ isMembersOnly: true, author })).toContain("only @aki");
    expect(removalText({ isMembersOnly: false, author })).toContain("stays public");
  });
});
