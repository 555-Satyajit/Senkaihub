import { describe, expect, it } from "vitest";
import { isOwnRow, parseWarTab, pinnedRow, warTabHref } from "./leaderboard";
import { standing } from "./test-data";

const items = [standing(1, "alpha"), standing(2, "beta"), standing(3, null)];

describe("highlight", () => {
  it("marks only the viewer's clan", () => {
    expect(items.map((row) => isOwnRow(row, standing(2, "beta")))).toEqual([false, true, false]);
  });

  it("marks nothing for somebody without a clan", () => {
    expect(items.some((row) => isOwnRow(row, null))).toBe(false);
  });
});

describe("pinned row", () => {
  const mine = standing(2, "beta");

  it("is there only while the clan's own row is out of sight", () => {
    expect(pinnedRow(items, mine, true)).toBeNull();
    expect(pinnedRow(items, mine, false)).toBe(mine);
  });

  it("stays when the clan is too far down to be listed", () => {
    const far = standing(140, "gamma");
    expect(pinnedRow(items, far, true)).toBe(far);
  });

  it("is missing for somebody without a clan in the table", () => {
    expect(pinnedRow(items, null, false)).toBeNull();
  });
});

describe("tabs", () => {
  it("come from the address and go back into it", () => {
    expect(parseWarTab("leaderboard")).toBe("leaderboard");
    expect(parseWarTab("other")).toBe("vote");
    expect(parseWarTab(null)).toBe("vote");
    expect(warTabHref("vote")).toBe("/wars");
    expect(warTabHref("leaderboard")).toBe("/wars?tab=leaderboard");
  });
});
