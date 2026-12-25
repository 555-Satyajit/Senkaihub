import { describe, expect, it } from "vitest";
import { apexChampionHref } from "./apex-format";
import {
  hasBrokenPeriodKey,
  hofViewHref,
  parseHofView,
  periodOptions,
  previousPeriodKey,
} from "./hof-view";

const periods = ["2026-W50", "2026-W48", "2026-W31"].map((periodKey) => ({
  periodKey,
  entryCount: 1,
}));

describe("Hall of Fame view in the URL", () => {
  it("defaults to the latest week of all categories", () => {
    expect(parseHofView("tab=hall-of-fame")).toEqual({
      periodType: "weekly",
      periodKey: undefined,
      scope: "all",
    });
  });

  it("opens champion badge links and writes them the same way", () => {
    const href = apexChampionHref({
      count: 1,
      bestRank: 1,
      latestPeriodType: "monthly",
      latestPeriodKey: "2026-12",
    });
    const view = parseHofView(href.split("?")[1]);
    expect(view).toEqual({ periodType: "monthly", periodKey: "2026-12", scope: "all" });
    expect(hofViewHref(view)).toBe("/apex?period=monthly&key=2026-12&tab=hall-of-fame");
  });

  it("drops malformed keys, periods and scopes", () => {
    for (const search of [
      "period=weekly&key=2026-12",
      "period=weekly&key=2026-W54",
      "period=monthly&key=2026-13",
      "period=daily&key=today",
      "scope=../x&key=",
    ]) {
      const view = parseHofView(search);
      expect(view.periodKey).toBeUndefined();
      expect(view.scope).toBe("all");
      expect(hasBrokenPeriodKey(search)).toBe(true);
    }
    expect(hasBrokenPeriodKey("period=weekly&key=2026-W50")).toBe(false);
    expect(hasBrokenPeriodKey("period=weekly")).toBe(false);
  });

  it("clears the key and scope when they go back to their defaults", () => {
    const view = { periodType: "yearly", periodKey: undefined, scope: "all" } as const;
    expect(hofViewHref(view, "tab=hall-of-fame&period=weekly&key=2026-W50&scope=art")).toBe(
      "/apex?tab=hall-of-fame&period=yearly",
    );
  });
});

describe("Hall of Fame periods", () => {
  it("finds the newest earlier period with winners", () => {
    expect(previousPeriodKey(periods, "2026-W51")).toBe("2026-W50");
    expect(previousPeriodKey(periods, "2026-W50")).toBe("2026-W48");
    expect(previousPeriodKey(periods, "2026-W31")).toBeUndefined();
  });

  it("always offers the period on screen", () => {
    expect(periodOptions(periods, "2026-W51")[0]).toBe("2026-W51");
    expect(periodOptions(periods, "2026-W48")).toEqual(["2026-W50", "2026-W48", "2026-W31"]);
    expect(periodOptions([], undefined)).toEqual([]);
  });
});
