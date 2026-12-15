import { describe, expect, it } from "vitest";
import {
  apexChampionHref,
  formatChampionTooltip,
  formatPeriodLabel,
  mapApiApexChampion,
} from "./apex-format";

describe("mapApiApexChampion", () => {
  it("returns null for nullish input", () => {
    expect(mapApiApexChampion(null)).toBeNull();
    expect(mapApiApexChampion(undefined)).toBeNull();
  });

  it("maps snake_case API payload to camelCase model", () => {
    expect(
      mapApiApexChampion({
        count: 3,
        best_rank: 1,
        latest_period_type: "weekly",
        latest_period_key: "2026-W50",
      })
    ).toEqual({
      count: 3,
      bestRank: 1,
      latestPeriodType: "weekly",
      latestPeriodKey: "2026-W50",
    });
  });
});

describe("formatPeriodLabel", () => {
  it("formats weekly ISO keys without leading zero", () => {
    expect(formatPeriodLabel("weekly", "2026-W50")).toBe("Week 50, 2026");
    expect(formatPeriodLabel("weekly", "2026-W04")).toBe("Week 4, 2026");
  });

  it("formats monthly keys as Month Year", () => {
    expect(formatPeriodLabel("monthly", "2026-12")).toBe("December 2026");
    expect(formatPeriodLabel("monthly", "2026-01")).toBe("January 2026");
  });

  it("returns yearly and unexpected keys verbatim", () => {
    expect(formatPeriodLabel("yearly", "2026")).toBe("2026");
    expect(formatPeriodLabel("weekly", "custom")).toBe("custom");
  });
});

describe("formatChampionTooltip and apexChampionHref", () => {
  it("uses singular placement for count=1", () => {
    expect(
      formatChampionTooltip({
        count: 1,
        bestRank: 2,
        latestPeriodType: "monthly",
        latestPeriodKey: "2026-12",
      })
    ).toBe("1 Hall of Fame placement · best #2 · latest December 2026");
  });

  it("uses plural placements and builds the Hall of Fame deep link", () => {
    const champion = {
      count: 3,
      bestRank: 1,
      latestPeriodType: "weekly" as const,
      latestPeriodKey: "2026-W50",
    };
    expect(formatChampionTooltip(champion)).toBe(
      "3 Hall of Fame placements · best #1 · latest Week 50, 2026"
    );
    expect(apexChampionHref(champion)).toBe(
      "/apex?tab=hall-of-fame&period=weekly&key=2026-W50"
    );
  });
});
