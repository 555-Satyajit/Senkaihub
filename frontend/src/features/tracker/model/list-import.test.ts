import { describe, expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import {
  hasColumns,
  importedText,
  importErrorText,
  importSummary,
  pickedEntries,
  unmatchedText,
  type ListMatch,
} from "./list-import";

const match = (id: number, unit: number): ListMatch => ({
  series: {
    id,
    title: `Series ${id}`,
    title_native: "",
    kind: "anime",
    subtype: "",
    status: "unknown",
    poster_url: "",
    blur_data_url: "",
    accent_color: "",
    total_units: null,
    total_confirmed: false,
  },
  unit,
  current_unit: 0,
});

describe("list import", () => {
  it("sends only what was ticked", () => {
    expect(pickedEntries([match(1, 5), match(2, 9)], new Set([2]))).toEqual([
      { series_id: 2, unit: 9 },
    ]);
    expect(pickedEntries([match(1, 5)], new Set())).toEqual([]);
  });

  it("sums up a dry run", () => {
    expect(importSummary({ updated: 42, unchanged: 3, unlocks: 7 })).toBe(
      "42 series will be updated. This unlocks 7 posts.",
    );
    expect(importSummary({ updated: 1, unchanged: 0, unlocks: 1 })).toContain("1 post.");
    expect(importSummary({ updated: 1, unchanged: 0, unlocks: 0 })).toContain("No vault posts");
    expect(importSummary({ updated: 0, unchanged: 3, unlocks: 0 })).toContain("Nothing will change");
    expect(importedText({ updated: 2, unchanged: 0, unlocks: 0 })).toBe("2 series updated.");
    expect(importedText({ updated: 2, unchanged: 0, unlocks: 3 })).toContain("3 posts unlocked");
  });

  it("says why an entry wasn't used", () => {
    expect(unmatchedText({ title: "Naruto", reason: "several_series" })).toContain("more than one");
    expect(unmatchedText({ title: "", reason: "not_found" })).toMatch(/^No title/);
  });

  it("needs the title and the progress column, and not the kind", () => {
    expect(hasColumns({ title: 0, unit: 1 })).toBe(true);
    expect(hasColumns({ title: 0, unit: null })).toBe(false);
  });

  it("shows the server's message except for its own failures", () => {
    const error = (status: number) => new ApiRequestError(status, { code: "x", message: "Too big." });
    expect(importErrorText(error(413))).toBe("Too big.");
    expect(importErrorText(error(500))).toContain("went wrong");
    expect(importErrorText(new TypeError("Failed to fetch"))).toContain("went wrong");
  });
});
