import { describe, expect, it } from "vitest";
import { CommentItem } from "./comment-types";
import {
  COMMENT_EDIT_WINDOW_MS,
  countComments,
  groupCommentsIntoThreads,
  isWithinEditWindow,
  mergeComments,
  updateCommentInTree,
} from "./comment-thread";

function c(id: string, parentId: string | null = null, content = `comment ${id}`): CommentItem {
  return {
    id,
    postId: "p1",
    author: { name: "A", username: "a", avatar: "", clan: "" },
    content,
    createdAt: "2026-12-01T00:00:00Z",
    timeAgo: "1d ago",
    shardsCount: 0,
    parentId,
    replies: [],
  };
}

describe("groupCommentsIntoThreads", () => {
  it("attaches nested replies to their root", () => {
    const roots = groupCommentsIntoThreads([c("1"), c("2", "1"), c("3", "2"), c("4")]);
    expect(roots.map((r) => r.id)).toEqual(["1", "4"]);
    expect(roots[0].replies!.map((r) => r.id)).toEqual(["2", "3"]);
  });

  it("treats replies to unloaded parents as roots", () => {
    const roots = groupCommentsIntoThreads([c("5", "99")]);
    expect(roots.map((r) => r.id)).toEqual(["5"]);
  });
});

describe("mergeComments", () => {
  it("threads replies that arrive on a later page under their loaded root", () => {
    const page1 = groupCommentsIntoThreads([c("1"), c("2")]);
    const merged = mergeComments(page1, [c("3", "1"), c("4")]);
    expect(merged.map((r) => r.id)).toEqual(["1", "2", "4"]);
    expect(merged[0].replies!.map((r) => r.id)).toEqual(["3"]);
  });

  it("skips comments that are already loaded", () => {
    const page1 = groupCommentsIntoThreads([c("1")]);
    expect(countComments(mergeComments(page1, [c("1"), c("2")]))).toBe(2);
  });
});

describe("updateCommentInTree", () => {
  const tree = groupCommentsIntoThreads([c("1"), c("2", "1"), c("3", "1")]);

  it("updates a root without dropping its replies", () => {
    const next = updateCommentInTree(tree, "1", (item) => ({ ...item, content: "edited", replies: [] }));
    expect(next[0].content).toBe("edited");
    expect(next[0].replies!.map((r) => r.id)).toEqual(["2", "3"]);
  });

  it("updates a nested reply", () => {
    const next = updateCommentInTree(tree, "3", (item) => ({ ...item, content: "edited reply" }));
    expect(next[0].replies![1].content).toBe("edited reply");
    expect(next[0].replies![0].content).toBe("comment 2");
  });
});

describe("isWithinEditWindow", () => {
  const created = "2026-12-01T00:00:00Z";
  const t0 = new Date(created).getTime();

  it("allows edits inside 15 minutes", () => {
    expect(isWithinEditWindow(created, t0 + COMMENT_EDIT_WINDOW_MS - 1)).toBe(true);
  });

  it("blocks edits after 15 minutes", () => {
    expect(isWithinEditWindow(created, t0 + COMMENT_EDIT_WINDOW_MS + 1)).toBe(false);
  });
});
