import { describe, expect, it } from "vitest";
import {
  countProgressByKind,
  filterProgressByKind,
  isSeriesCompleted,
  parseChroniclesTab,
  progressPercent,
  progressSummary,
} from "./chronicles";
import type { Progress, Series } from "./series";

const makeSeries = (overrides: Partial<Series> = {}): Series => ({
  id: 1,
  title: "Frieren",
  title_native: "葬送のフリーレン",
  kind: "anime",
  subtype: "tv",
  status: "finished",
  poster_url: "",
  blur_data_url: "",
  accent_color: "",
  total_units: 28,
  total_confirmed: true,
  ...overrides,
});

const makeProgress = (series: Series, unit: number): Progress => ({
  series,
  unit,
  source: "self",
  updated_at: "2027-01-01T00:00:00Z",
});

describe("parseChroniclesTab", () => {
  it("accepts valid tab slugs and defaults to journal", () => {
    expect(parseChroniclesTab("journal")).toBe("journal");
    expect(parseChroniclesTab("oracle")).toBe("oracle");
    expect(parseChroniclesTab("akashic")).toBe("akashic");
    expect(parseChroniclesTab("unknown")).toBe("journal");
    expect(parseChroniclesTab(null)).toBe("journal");
  });
});

describe("filterProgressByKind and countProgressByKind", () => {
  const anime = makeProgress(makeSeries({ id: 1, kind: "anime" }), 12);
  const manga = makeProgress(makeSeries({ id: 2, kind: "manga", title: "Vagabond" }), 40);
  const items = [anime, manga];

  it("filters by kind cleanly", () => {
    expect(filterProgressByKind(items, "all")).toEqual(items);
    expect(filterProgressByKind(items, "anime")).toEqual([anime]);
    expect(filterProgressByKind(items, "manga")).toEqual([manga]);
  });

  it("counts anime, manga, manhwa, manhua, and total", () => {
    expect(countProgressByKind(items)).toEqual({
      all: 2,
      anime: 1,
      manga: 1,
      manhwa: 0,
      manhua: 0,
    });
  });
});

describe("progress helpers", () => {
  it("formats summary with or without a confirmed total", () => {
    expect(progressSummary(makeSeries(), 12)).toBe("Ep 12 / 28");
    expect(progressSummary(makeSeries({ kind: "manga", total_confirmed: false }), 15)).toBe("Ch 15");
  });

  it("computes clamped percentage only for confirmed totals", () => {
    expect(progressPercent(makeSeries({ total_units: 20 }), 10)).toBe(50);
    expect(progressPercent(makeSeries({ total_units: 20 }), 30)).toBe(100);
    expect(progressPercent(makeSeries({ total_confirmed: false }), 10)).toBeNull();
    expect(progressPercent(makeSeries({ total_units: null }), 10)).toBeNull();
  });

  it("detects completion only when total is confirmed", () => {
    expect(isSeriesCompleted(makeSeries({ total_units: 28 }), 28)).toBe(true);
    expect(isSeriesCompleted(makeSeries({ total_units: 28 }), 27)).toBe(false);
    expect(isSeriesCompleted(makeSeries({ total_confirmed: false, total_units: 12 }), 12)).toBe(false);
  });
});
