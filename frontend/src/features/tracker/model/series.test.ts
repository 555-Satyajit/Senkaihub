import { describe, expect, it } from "vitest";
import { highestUnit, parseUnit, seriesKindLabel, stepUnit, type Series } from "./series";

const series: Series = {
  id: 1,
  title: "Frieren",
  title_native: "",
  kind: "anime",
  subtype: "tv",
  status: "finished",
  poster_url: "",
  blur_data_url: "",
  accent_color: "",
  total_units: 28,
  total_confirmed: true,
};

describe("series totals", () => {
  it("counts only when an admin confirmed them", () => {
    expect(highestUnit(series)).toBe(28);
    expect(highestUnit({ ...series, total_confirmed: false })).toBe(10_000);
    expect(seriesKindLabel(series)).toBe("Anime · 28 episodes");
    expect(seriesKindLabel({ ...series, kind: "manga", total_units: 1 })).toBe("Manga · 1 chapter");
    expect(seriesKindLabel({ ...series, total_confirmed: false })).toBe("Anime");
  });
});

describe("parseUnit", () => {
  it("takes whole numbers in the range and nothing else", () => {
    expect(parseUnit(" 12 ", 0, 28)).toBe(12);
    expect(parseUnit("0", 0, 28)).toBe(0);
    for (const text of ["", "1.5", "-1", "1e2", "abc", "29"]) {
      expect(parseUnit(text, 0, 28)).toBeNull();
    }
    expect(parseUnit("0", 1, 28)).toBeNull();
  });
});

describe("stepUnit", () => {
  it("stays in the range", () => {
    expect(stepUnit("12", 1, 0, 28)).toBe("13");
    expect(stepUnit("28", 1, 0, 28)).toBe("28");
    expect(stepUnit("0", -1, 0, 28)).toBe("0");
    expect(stepUnit("99", -1, 0, 28)).toBe("28");
  });

  it("starts from the lowest one when the field is empty", () => {
    expect(stepUnit("", 1, 1, 28)).toBe("1");
    expect(stepUnit("", -1, 1, 28)).toBe("1");
  });
});
